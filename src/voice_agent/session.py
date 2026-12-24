# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""One user session: provider chain, limits, and an ordered way out to the browser."""

import asyncio
import json
import struct
import time
from collections import deque
from collections.abc import Callable

from .tools import ToolBox
from .voice.base import Conversation, ProviderUnavailable

AUDIO, FRAME = 1, 2
MAX_SWITCHES = 10
STABLE_S = 20
MAX_OUTBOX = 3000


class Outbox:
    """Events and audio keep their order. Of the screen frames only the latest one is sent."""

    def __init__(self, send_text, send_bytes):
        self._send_text = send_text
        self._send_bytes = send_bytes
        self._queue: deque = deque()
        self._frame: bytes | None = None
        self._wake = asyncio.Event()
        self.turn = 0

    async def emit(self, kind: str, **data) -> None:
        if kind == "interrupted":
            # Audio of the stopped turn that has not left yet must not be played.
            self.turn += 1
            self._queue = deque(x for x in self._queue if isinstance(x, str))
            data["turn"] = self.turn
        self._put(json.dumps({"type": kind, **data}, ensure_ascii=False, default=str))

    async def audio(self, pcm: bytes) -> None:
        self._put(struct.pack("<BxH", AUDIO, self.turn % 65536) + pcm)

    def frame(self, jpeg: bytes) -> None:
        self._frame = struct.pack("<BxH", FRAME, 0) + jpeg
        self._wake.set()

    def _put(self, item) -> None:
        if len(self._queue) >= MAX_OUTBOX:
            raise ConnectionError("the browser does not read fast enough")
        self._queue.append(item)
        self._wake.set()

    async def run(self) -> None:
        while True:  # ends by cancellation together with the session
            await self._wake.wait()
            self._wake.clear()
            while self._queue:
                item = self._queue.popleft()
                await (self._send_text if isinstance(item, str) else self._send_bytes)(item)
            if self._frame:
                frame, self._frame = self._frame, None
                await self._send_bytes(frame)

    async def flush(self) -> None:
        while self._queue:
            item = self._queue.popleft()
            await (self._send_text if isinstance(item, str) else self._send_bytes)(item)


class Watch:
    """Session and idle limits. Speech, typing and tools count as activity, silence does not."""

    def __init__(
        self, session_s: float, idle_s: float, clock: Callable[[], float] = time.monotonic
    ):
        self._clock = clock
        self._end = clock() + session_s
        self._idle_s = idle_s
        self._last = clock()

    def touch(self) -> None:
        self._last = self._clock()

    def expired(self) -> str | None:
        now = self._clock()
        if now >= self._end:
            return "session_limit"
        if now - self._last >= self._idle_s:
            return "idle"
        return None


async def run_providers(providers: list, talk: Conversation) -> None:
    """Keep the conversation alive through broken connections and exhausted keys."""
    index = 0
    for _ in range(MAX_SWITCHES):
        if index >= len(providers):
            break
        provider = providers[index]
        await talk.toolbox.settle()  # a running save must end before anyone describes the state
        talk.inbox.clear_audio()
        started = time.monotonic()
        await talk.emit("provider", name=provider.name)
        try:
            await provider.run(talk)
        except ProviderUnavailable as e:
            await talk.emit("provider_lost", name=provider.name, reason=str(e))
            await talk.emit("interrupted")
        # A connection that worked for a while deserves another try, a dead one does not.
        if time.monotonic() - started < STABLE_S:
            index += 1


def handle_client(message: dict, talk: Conversation, toolbox: ToolBox) -> bool:
    """Apply one JSON message from the page. False means the user wants to finish."""
    kind = message.get("type")
    if kind == "text":
        text = str(message.get("text", "")).strip()[:500]
        if text:
            # Square brackets mark system messages, so the user cannot use them.
            talk.push("text", text.replace("[", "(").replace("]", ")"))
    elif kind == "confirm":
        if toolbox.button_confirm(message.get("version")):
            talk.push("note", "[The user pressed the Confirm button: yes, save it now.]")
    elif kind == "cancel":
        toolbox.withdraw()
        no = {"uk": "Ні, не зберігай. Скасуй цей контакт."}
        talk.push("text", no.get(talk.language, "No, do not save. Cancel this contact."))
    elif kind == "mic_off":
        talk.push("audio_end", None)
    elif kind == "stop":
        return False
    return True
