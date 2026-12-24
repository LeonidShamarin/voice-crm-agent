"""Shared part of all voice providers: what comes in, what goes out, who called which tool."""

import asyncio
from collections import deque
from dataclasses import dataclass, field

from ..tools import Emit, ToolBox

MAX_CORRECTIONS = 3
MAX_AUDIO = 400  # 16 s in 40 ms chunks
MAX_NOTES = 50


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

    def push(self, kind: str, data) -> None:
        self.inbox.put(kind, data)

    async def user_text(self, text: str) -> None:
        self.toolbox.user_said(text)
        await self.emit("user", text=text)

    async def agent_text(self, text: str) -> None:
        self.toolbox.agent_spoke()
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
