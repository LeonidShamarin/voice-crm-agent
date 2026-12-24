# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Shared part of all voice providers: what comes in, what goes out, who called which tool."""

import array
import asyncio
import math
import time
from collections import deque
from dataclasses import dataclass, field

from ..tools import Emit, ToolBox

MAX_CORRECTIONS = 3
MAX_AUDIO = 400  # 16 s in 40 ms chunks
MAX_NOTES = 50
MIN_SPEECH = 250  # loudness (RMS) of quiet speech
MIN_FLOOR = 60  # after digital silence steady noise must not count as speech for a minute


class ProviderUnavailable(RuntimeError):
    """This provider or key cannot continue. The next one in the chain takes over."""


class Inbox:
    """What the user sends. Typed words and buttons go first and are never pushed out by audio."""

    def __init__(self):
        self._audio: deque = deque(maxlen=MAX_AUDIO)
        self._notes: deque = deque(maxlen=MAX_NOTES)
        self._wake = asyncio.Event()

    def put(self, kind: str, data) -> None:
        (self._audio if kind.startswith("audio") else self._notes).append((kind, data))
        self._wake.set()

    def put_back(self, item: tuple) -> None:
        self._notes.appendleft(item)
        self._wake.set()

    async def get(self) -> tuple:
        while not (self._notes or self._audio):
            self._wake.clear()
            await self._wake.wait()
        return (self._notes or self._audio).popleft()

    def clear_audio(self) -> None:
        self._audio.clear()


@dataclass
class Conversation:
    """One user session. Survives a switch from one provider to another."""

    toolbox: ToolBox
    emit: Emit
    send_audio: object  # async callable(bytes), PCM 16-bit mono 24 kHz
    language: str = "en"
    inbox: Inbox = field(default_factory=Inbox)
    corrections: int = 0
    turns: int = 0
    greeted: bool = False

    _floor: float = 100.0
    _loud: int = 0

    def push(self, kind: str, data) -> None:
        if kind == "audio" and isinstance(data, bytes) and data:
            self._listen(data)
        self.inbox.put(kind, data)

    def _listen(self, pcm: bytes) -> None:
        """Tell the toolbox when somebody speaks: the transcript comes only after the phrase."""
        samples = array.array("h", pcm)
        level = math.sqrt(sum(x * x for x in samples) / len(samples))
        if level > max(MIN_SPEECH, 3 * self._floor):
            self._loud += 1
            self._floor = min(self._floor * 1.01, 3000)  # steady noise stops counting as speech
        else:
            self._loud = 0
            self._floor = max(MIN_FLOOR, self._floor + 0.05 * (level - self._floor))
        if self._loud >= 3:  # shorter sounds are clicks
            self.toolbox.voice_at = time.monotonic()

    async def user_text(self, text: str) -> None:
        self.toolbox.user_said(text)
        await self.emit("user", text=text)

    async def agent_text(self, text: str) -> None:
        self.greeted = True
        self.toolbox.agent_spoke(text)
        await self.emit("agent", text=text)

    async def turn_done(self, agent_text: str) -> bool:
        """Close the agent's turn. True means it claimed a save that did not happen."""
        self.turns += 1
        await self.emit("turn_done")
        if self.toolbox.false_claim(agent_text) and self.corrections < MAX_CORRECTIONS:
            self.corrections += 1
            await self.emit("correction")
            return True
        return False
