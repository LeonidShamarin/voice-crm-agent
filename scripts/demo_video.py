# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Records a real voice talk with the page: picture, the user's voice and the agent's voice.

Usage: ACCESS_CODE=... python scripts/demo_video.py URL OUT.mp4 [voice]
Needs ffmpeg. The user is a synthetic voice that speaks into a virtual microphone.
"""

import array
import asyncio
import base64
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "eval"))
from playwright.async_api import Error, async_playwright  # noqa: E402
from speech import speech  # noqa: E402

WORK = Path(__file__).resolve().parents[1] / ".artifacts"
RATE = 24000
MAX_FRAMES = 15000
MAX_SECONDS = 240
# A microphone the script can speak into while the page is running.
MICROPHONE = """
navigator.mediaDevices.getUserMedia = async () => {
  const ctx = new AudioContext({ sampleRate: 16000 });
  const out = ctx.createMediaStreamDestination();
  window.sayPcm = (b64) => {
    const raw = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const pcm = new Int16Array(raw.buffer), buffer = ctx.createBuffer(1, pcm.length, 16000);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < pcm.length; i++) data[i] = pcm[i] / 32768;
    const source = ctx.createBufferSource();
    source.buffer = buffer; source.connect(out); source.start();
  };
  return out.stream;
};
"""


class Sound:
    """Puts both voices on one time line, the way the page plays them."""

    def __init__(self):
        self.zero = time.monotonic()
        self.track = array.array("i", bytes(4 * RATE * MAX_SECONDS))
        self.agent: list[tuple[int, array.array]] = []
        self.next = 0
        self.agent_until = 0.0
        self.turn = 0

    def now(self) -> int:
        return int((time.monotonic() - self.zero) * RATE)

    def on_frame(self, payload) -> None:
        if isinstance(payload, str):
            message = json.loads(payload)
            if message.get("type") == "interrupted":
                now, self.turn = self.now(), message["turn"]
                self.agent = [(at, pcm[: max(0, now - at)]) for at, pcm in self.agent if at < now]
                self.next = now
            return
        if payload[0] != 1 or int.from_bytes(payload[2:4], "little") != self.turn % 65536:
            return
        pcm = array.array("h", payload[4:])
        at = max(self.next, self.now() + int(0.06 * RATE))
        self.agent.append((at, pcm))
        self.next = at + len(pcm)

    def user(self, pcm16k: bytes) -> None:
        source, at = array.array("h", pcm16k), self.now()
        for i in range(len(source) * 3 // 2):
            self._add(at + i, source[i * 2 // 3])

    def _add(self, i: int, value: int) -> None:
        if i < len(self.track):
            self.track[i] += value

    async def agent_done(self, turns, before: int, limit: float = 30) -> None:
        end = time.monotonic() + limit
        while time.monotonic() < end:
            if turns[0] > before and self.now() > self.next + int(0.5 * RATE):
                return
            await asyncio.sleep(0.05)
        raise TimeoutError("the agent did not answer")

    def save(self, path: Path, seconds: float) -> None:
        for at, pcm in self.agent:
            for i, value in enumerate(pcm):
                self._add(at + i, value)
        n = min(int(seconds * RATE), len(self.track))
        data = array.array("h", (max(-32768, min(32767, x)) for x in self.track[:n]))
        with wave.open(str(path), "wb") as w:
            w.setparams((1, 2, RATE, 0, "NONE", ""))
            w.writeframes(data.tobytes())


class Film:
    """Frames of the page with their times: sharper than the built-in video of Playwright."""

    def __init__(self):
        self.folder = WORK / "frames"
        shutil.rmtree(self.folder, ignore_errors=True)
        self.folder.mkdir(parents=True)
        self.times: list[float] = []

    async def start(self, page) -> None:
        self.cdp = await page.context.new_cdp_session(page)
        self.cdp.on("Page.screencastFrame", lambda e: asyncio.ensure_future(self._frame(e)))
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 88})

    async def _frame(self, event) -> None:
        with contextlib.suppress(Error):  # the page may be closing
            await self.cdp.send("Page.screencastFrameAck", {"sessionId": event["sessionId"]})
        if len(self.times) < MAX_FRAMES:
            name = self.folder / f"{len(self.times):05}.jpg"
            self.times.append(time.monotonic())
            name.write_bytes(base64.b64decode(event["data"]))

    def write_list(self, begin: float, end: float) -> Path:
        """A list for ffmpeg: every frame stays until the next one."""
        first = max([i for i, t in enumerate(self.times) if t <= begin], default=0)
        lines = []
        for i in range(first, len(self.times)):
            at = max(begin, self.times[i])
            until = self.times[i + 1] if i + 1 < len(self.times) else end
            if at >= end:
                break
            lines.append(f"file 'frames/{i:05}.jpg'\nduration {min(until, end) - at:.4f}\n")
        path = WORK / "frames.txt"
        path.write_text("".join(lines), encoding="utf-8")
        return path


async def main() -> int:
    url, out = sys.argv[1], sys.argv[2]
    voice = sys.argv[3] if len(sys.argv) > 3 else "gemini:Achird"
    lines = {
        "add": "Hi! Please add Emma Coleman. Her email is emma dot coleman at example dot com.",
        "phone": "Sure, it's three eight zero, nine six, four eight two, eight nine, zero two.",
        "stop": "Oh, wait, stop. Sorry, the last name is Anderson.",
        "yes": "Yes, save it.",
        "remind": "Great. Now remind me to call her tomorrow at three in the afternoon.",
        "yes2": "Yes, that's right, save it.",
        "edit": "One more thing. Find Emma Anderson and change her city to Chicago.",
        "yes3": "Perfect, save it please.",
        "bye": "No, that's all. Thank you!",
    }
    said = {k: await asyncio.to_thread(speech, x, voice) for k, x in lines.items()}
    size = {"width": 1440, "height": 900}
    turns = [0]
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chromium", headless=True, args=["--enable-gpu"])
        try:
            ctx = await browser.new_context(viewport=size, locale="en-US")
            await ctx.add_init_script(MICROPHONE)
            sound = Sound()
            page = await ctx.new_page()
            page.on("pageerror", lambda e: print("page error:", e))

            def on_frame(payload):
                sound.on_frame(payload)
                if isinstance(payload, str) and json.loads(payload)["type"] == "turn_done":
                    turns[0] += 1

            page.on("websocket", lambda ws: ws.on("framereceived", on_frame))
            await page.goto(url.rstrip("/") + "/?3d")
            await page.wait_for_selector("#avatar.ready", timeout=30000)
            film = Film()
            await film.start(page)
            if code := os.environ.get("ACCESS_CODE"):
                await page.fill("#code", code)
            await page.wait_for_timeout(2500)
            opened = time.monotonic()
            await page.click("#start")

            async def say(i: str, wait: bool = True) -> None:
                before = turns[0]
                await page.evaluate("(x) => sayPcm(x)", base64.b64encode(said[i]).decode())
                await asyncio.to_thread(sound.user, said[i])
                if wait:
                    await sound.agent_done(turns, before)

            await sound.agent_done(turns, 0)
            confirming = page.locator('#state[data-status="confirming"]')
            question = page.locator("#chat .agent:last-child", has_text=re.compile(r"\?\s*$"))
            saved = page.locator('#state[data-status="saved"]')

            async def agree(i: str) -> None:
                """Hear the read-back to its question, say yes and wait for the checked record."""
                await confirming.wait_for(timeout=40000)
                await question.wait_for(timeout=40000)
                end = time.monotonic() + 40
                while sound.now() < sound.next + int(0.6 * RATE) and time.monotonic() < end:
                    await asyncio.sleep(0.05)
                await say(i)
                await saved.wait_for(timeout=40000)
                shown = (await page.locator("#values").inner_text()).split("\n")
                print(f"{sound.now() / RATE:.0f} s, saved:", shown)

            await say("add")
            await say("phone", wait=False)
            await confirming.wait_for(timeout=40000)
            await page.wait_for_timeout(4500)  # interrupt the read-back in the middle
            await say("stop")
            await agree("yes")
            await say("remind", wait=False)
            await agree("yes2")
            await say("edit", wait=False)
            await agree("yes3")
            await say("bye")
            await page.wait_for_timeout(1500)
            print((await page.locator("#chat").inner_text())[-6000:])
            print("record:", re.sub(r".*/", "", await page.get_attribute("#record", "href") or ""))
            seconds = time.monotonic() - sound.zero
            start = max(0.0, opened - sound.zero - 2)
            frames = film.write_list(sound.zero + start, sound.zero + seconds)
            print("frames:", len(film.times))
        except Exception:
            print(await page.locator("#chat").inner_text())
            raise
        finally:
            await browser.close()
    sound.save(WORK / "demo.wav", seconds)
    cut = ["-ss", f"{start:.2f}", "-t", f"{seconds - start:.2f}"]
    await asyncio.to_thread(
        subprocess.run,
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(frames), *cut, "-i",
         str(WORK / "demo.wav"), "-r", "25", "-c:v", "libx264", "-crf", "23", "-preset", "medium",
         "-pix_fmt", "yuv420p", "-threads", "3", "-c:a", "aac", "-b:a", "96k", "-movflags",
         "+faststart", out],
        check=True, timeout=400,
    )  # fmt: skip
    shutil.rmtree(film.folder, ignore_errors=True)
    print(f"{seconds - start:.0f} s, {Path(out).stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
