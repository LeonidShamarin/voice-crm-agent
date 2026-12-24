"""Plays one dialogue in the real page and records a silent video.

Usage: python scripts/demo_video.py URL OUT.webm
"""

import asyncio
import random
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "eval"))
from playwright.async_api import async_playwright  # noqa: E402
from speech import speech  # noqa: E402

WORK = Path(__file__).resolve().parents[1] / ".artifacts"


async def main() -> int:
    url, out = sys.argv[1], sys.argv[2]
    last = random.choice(["Coleman", "Bennett", "Harrison", "Preston", "Wallace"])
    number = random.randint(100, 999)
    mic = WORK / f"demo_mic_{random.randint(0, 10**9)}.wav"
    phrase = speech(
        f"Please add Emma {last}. Her email is emma {' '.join(str(number))} at example dot com. No phone."
    )
    with wave.open(str(mic), "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", ""))
        w.writeframes(bytes(32000 * 8) + phrase + bytes(32000 * 90))
    size = {"width": 1360, "height": 720}
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            channel="chromium",
            headless=True,
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                f"--use-file-for-fake-audio-capture={mic.as_posix()}%noloop",
            ],
        )
        try:
            ctx = await browser.new_context(
                viewport=size,
                record_video_dir=WORK,
                record_video_size=size,
                permissions=["microphone"],
            )
            page = await ctx.new_page()
            page.on("pageerror", lambda e: print("page error:", e))
            await page.goto(url)
            await page.click("#start")
            confirming = page.locator('#state[data-status="confirming"]')
            for _ in range(3):
                try:
                    await confirming.wait_for(timeout=28000)
                    break
                except Exception:
                    await page.fill("#text", "No phone, that is all")
                    await page.press("#text", "Enter")
            await page.wait_for_timeout(3500)
            await page.locator("#text").press_sequentially(
                "Wait, the last name is Anderson", delay=45
            )
            await page.press("#text", "Enter")
            await page.locator("#values dd", has_text="Anderson").wait_for(timeout=20000)
            await confirming.wait_for(timeout=20000)
            await page.wait_for_timeout(6000)
            await page.click("#confirm")
            await page.locator('#state[data-status="saved"]').wait_for(timeout=30000)
            await page.wait_for_timeout(5000)
            print("saved:", (await page.locator("#values").inner_text()).split("\n"))
            await page.click("#stop")
            await page.locator("#start").wait_for(timeout=30000)
            video = page.video
            await ctx.close()
            await video.save_as(out)
        finally:
            await browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
