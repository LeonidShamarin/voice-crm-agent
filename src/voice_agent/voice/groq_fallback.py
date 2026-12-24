# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Reserve voice: Groq Whisper -> language model with the same tools -> speech in the browser."""

import array
import asyncio
import io
import json
import math
import time
import wave

import httpx

from ..prompts import CORRECTION, GREETING, resumed, system_prompt
from ..tools import TOOL_SPECS
from .base import Conversation, ProviderUnavailable

URL = "https://api.groq.com/openai/v1"
STT_MODEL = "whisper-large-v3-turbo"
LLM_MODEL = "openai/gpt-oss-120b"
RATE = 16000
CHARS_PER_S = 14  # the usual speed of browser voices
MAX_STEPS = 8
MAX_ATTEMPTS = 4
MAX_HISTORY = 40

START_RMS = 550
MIN_VOICED_S = 0.25
SILENCE_S = 0.7
MAX_UTTERANCE_S = 20


def rms(pcm: bytes) -> float:
    samples = array.array("h", pcm[: len(pcm) // 2 * 2])
    return math.sqrt(sum(s * s for s in samples) / len(samples)) if samples else 0.0


class SpeechDetector:
    """Cuts the microphone stream into utterances by loudness."""

    def __init__(self):
        self.reset()

    def reset(self) -> None:
        self.pre = b""
        self.speech = b""
        self.voiced = 0.0
        self.silence = 0.0

    @property
    def talking(self) -> bool:
        return self.voiced >= MIN_VOICED_S

    def feed(self, pcm: bytes) -> bytes | None:
        """Returns a finished utterance or None."""
        seconds = len(pcm) / 2 / RATE
        loud = rms(pcm) > START_RMS
        if not self.speech and not loud:
            self.pre = (self.pre + pcm)[-RATE * 2 * 3 // 10 :]
            return None
        if not self.speech:
            self.speech = self.pre
        self.speech += pcm
        self.voiced += seconds if loud else 0
        self.silence = 0.0 if loud else self.silence + seconds
        full = len(self.speech) / 2 / RATE >= MAX_UTTERANCE_S
        if self.silence >= SILENCE_S or full:
            result = self.speech if self.talking else None
            self.reset()
            return result
        return None


def to_wav(pcm: bytes) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return out.getvalue()


class GroqFallback:
    name = "groq"

    def __init__(self, keys: tuple[str, ...], country_code: str = "", transport=None):
        self._keys = keys
        self._country_code = country_code
        self._transport = transport
        self._history: list[dict] = []
        self._last_say = ("", 0.0)
        self._unheard = ""  # a finished answer whose sound was stopped by the user
        self._cut_off = False  # the last answer was dropped because the user made a sound

    async def _post(self, client: httpx.AsyncClient, path: str, **kwargs) -> dict:
        error = ""
        for attempt in range(MAX_ATTEMPTS):
            key = self._keys[attempt % len(self._keys)]
            try:
                r = await client.post(
                    URL + path, headers={"Authorization": f"Bearer {key}"}, **kwargs
                )
            except httpx.HTTPError as e:
                error = type(e).__name__
                continue
            if r.status_code == 200:
                return r.json()
            error = f"HTTP {r.status_code}"
            if r.status_code == 400 and "tool_use_failed" in r.text:
                continue  # the model produced a malformed call, a new sample usually helps
            if r.status_code in (429, 500, 502, 503):
                if attempt + 1 >= len(self._keys):
                    await asyncio.sleep(min(float(r.headers.get("retry-after", 1) or 1), 5))
                continue
            if r.status_code not in (401, 403):
                break
        raise ProviderUnavailable(f"Groq {path}: {error}")

    async def run(self, talk: Conversation) -> None:
        if not self._keys:
            raise ProviderUnavailable("no Groq key")
        system = system_prompt(talk.language, self._country_code, talk.toolbox.now())
        self._history = [{"role": "system", "content": system}]
        detector = SpeechDetector()
        interrupted = asyncio.Event()
        pending: asyncio.Queue = asyncio.Queue()
        talk.toolbox.unread = interrupted.is_set  # "yes... no, wait": the words come later
        async with httpx.AsyncClient(timeout=30, transport=self._transport) as client:
            fresh = talk.turns == 0 and not talk.greeted
            pending.put_nowait(("system", GREETING if fresh else resumed(talk.toolbox.summary())))
            worker = asyncio.create_task(self._work(client, talk, pending, interrupted))
            getter = asyncio.create_task(talk.inbox.get())
            try:
                while True:  # ends with the session or when the worker fails
                    await asyncio.wait({getter, worker}, return_when=asyncio.FIRST_COMPLETED)
                    if worker.done():
                        worker.result()
                        raise ProviderUnavailable("the worker stopped")
                    kind, data = getter.result()
                    getter = asyncio.create_task(talk.inbox.get())
                    if kind == "audio":
                        was_talking = detector.talking
                        utterance = detector.feed(data)
                        if detector.talking and not was_talking:
                            interrupted.set()
                            text, at = self._last_say
                            still_sounds = time.monotonic() - at < len(text) / CHARS_PER_S
                            self._unheard = text if still_sounds else ""
                            await talk.emit("interrupted")
                        if utterance:
                            pending.put_nowait(("audio", utterance))
                    elif kind != "audio_end":
                        interrupted.set()
                        await talk.emit("interrupted")
                        pending.put_nowait((kind, data))
            finally:
                talk.toolbox.unread = lambda: False
                getter.cancel()
                worker.cancel()
                await asyncio.gather(getter, worker, return_exceptions=True)

    async def _work(self, client, talk: Conversation, pending, interrupted) -> None:
        while True:  # ends by cancellation together with the session
            kind, data = await pending.get()
            interrupted.clear()
            if kind == "audio":
                reply = await self._post(
                    client,
                    "/audio/transcriptions",
                    files={"file": ("speech.wav", to_wav(data), "audio/wav")},
                    data={"model": STT_MODEL, "language": talk.language, "temperature": "0"},
                )
                data = (reply.get("text") or "").strip()
                if not data:  # a cough, not words: finish the answer it has cut off
                    if self._cut_off:
                        await self._answer(client, talk, interrupted)
                    elif self._unheard:
                        await self._say(talk, self._unheard)
                    continue
            if kind in ("audio", "text"):
                await talk.user_text(" " + data)
            self._history.append({"role": "user", "content": data})
            if await self._answer(client, talk, interrupted):
                self._history.append({"role": "user", "content": CORRECTION})
                await self._answer(client, talk, interrupted)

    async def _answer(self, client, talk: Conversation, interrupted) -> bool:
        self._cut_off = False
        tools = [{"type": "function", "function": t} for t in TOOL_SPECS]
        for _ in range(MAX_STEPS):
            self._trim()
            reply = await self._post(
                client,
                "/chat/completions",
                json={
                    "model": LLM_MODEL,
                    "messages": self._history,
                    "tools": tools,
                    "tool_choice": "auto" if talk.toolbox.user_started else "none",
                    "temperature": 0.2,
                    "reasoning_effort": "low",
                },
            )
            message = reply["choices"][0]["message"]
            calls = message.get("tool_calls") or []
            text = (message.get("content") or "").strip()
            if interrupted.is_set():
                self._cut_off = True
                return False  # the user has said something new, this answer is outdated
            entry = {"role": "assistant", "content": text}
            if calls:
                entry["tool_calls"] = calls
            self._history.append(entry)
            if text:
                await talk.agent_text(text)
                await self._say(talk, text)
            if not calls:
                return await talk.turn_done(text)
            for call in calls:
                try:
                    args = json.loads(call["function"].get("arguments") or "{}")
                    if not isinstance(args, dict):
                        raise ValueError
                except ValueError:
                    args = {}
                name = call["function"]["name"]
                # A pause inside a sentence looks like an interruption. The values that were
                # already said must not be lost; anything that matters more waits.
                if interrupted.is_set() and name != "set_field":
                    result = {
                        "ok": False,
                        "error": "interrupted",
                        "message": "Not started: the user went on speaking. Call it again if it "
                        "still applies after the next message.",
                    }
                else:
                    result = await talk.toolbox.call(name, args)
                self._history.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )
            if interrupted.is_set():
                self._cut_off = True
                return False
        return False

    async def _say(self, talk: Conversation, text: str) -> None:
        self._last_say, self._unheard = (text, time.monotonic()), ""
        await talk.emit("say", text=text, language=talk.language)

    def _trim(self) -> None:
        if len(self._history) <= MAX_HISTORY:
            return
        tail = self._history[-MAX_HISTORY + 10 :]
        while tail and tail[0]["role"] != "user":
            tail.pop(0)
        self._history = [self._history[0], *tail]
