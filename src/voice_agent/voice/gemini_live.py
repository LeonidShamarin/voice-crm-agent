# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Gemini Live: speech in, speech out, tools in between, interruption built in."""

import asyncio
import contextlib
from collections.abc import Callable
from datetime import datetime

from google import genai
from google.genai import types

from ..prompts import CORRECTION, GREETING, resumed, system_prompt
from ..tools import TOOL_SPECS
from .base import Conversation, ProviderUnavailable

LANGUAGE_CODES = {"en": "en-US", "uk": "uk-UA"}
CONNECT_TIMEOUT_S = 12


def live_config(language: str, country_code: str, now: datetime | None = None) -> dict:
    # BLOCKING needs the default (minimal) thinking level, so thinking_config is left out.
    # Without a hint a short or accented phrase may be taken for some third language.
    spoken = sorted(LANGUAGE_CODES.values(), key=lambda code: code != LANGUAGE_CODES[language])
    functions = [{**t, "behavior": "BLOCKING"} for t in TOOL_SPECS]
    return {
        "response_modalities": ["AUDIO"],
        "system_instruction": system_prompt(language, country_code, now),
        "tools": [{"function_declarations": functions}],
        "input_audio_transcription": {"language_codes": spoken},
        "output_audio_transcription": {},
        "speech_config": {
            "language_code": LANGUAGE_CODES[language],
            "voice_config": {"prebuilt_voice_config": {"voice_name": "Kore"}},
        },
        "realtime_input_config": {
            "automatic_activity_detection": {"silence_duration_ms": 700, "prefix_padding_ms": 200}
        },
    }


MAX_SILENCE_S = 600  # longer than any session


class GeminiLive:
    def __init__(
        self, key: str, model: str, country_code: str = "", client_factory: Callable = None
    ):
        self.name = model
        self._key = key
        self._country_code = country_code
        self._client_factory = client_factory or genai.Client

    async def run(self, talk: Conversation) -> None:
        """Talk until the connection ends. Always raises ProviderUnavailable or is cancelled."""
        client = self._client_factory(api_key=self._key, http_options={"api_version": "v1beta"})
        connection = client.aio.live.connect(
            model=self.name,
            config=live_config(talk.language, self._country_code, talk.toolbox.now()),
        )
        try:
            async with asyncio.timeout(CONNECT_TIMEOUT_S):
                session = await connection.__aenter__()
        except (RecursionError, MemoryError):
            raise
        except Exception as e:
            raise ProviderUnavailable(f"{type(e).__name__}: {str(e)[:200]}") from None
        try:
            await _Session(session, talk).run()
        except (RecursionError, MemoryError, ProviderUnavailable):
            raise
        except Exception as e:
            raise ProviderUnavailable(f"{type(e).__name__}: {str(e)[:200]}") from None
        finally:
            with contextlib.suppress(Exception):
                await connection.__aexit__(None, None, None)


class _Session:
    def __init__(self, session, talk: Conversation):
        self.session = session
        self.talk = talk
        self.calls: asyncio.Queue = asyncio.Queue()
        self.cancelled: set[str] = set()
        self.agent_text = ""
        self.sounded = talk.greeted  # has the user heard anything from the agent?
        self.pressed = False  # a button of the page

    async def run(self) -> None:
        fresh = self.talk.turns == 0 and not self.talk.greeted
        await self.session.send_realtime_input(
            text=GREETING if fresh else resumed(self.talk.toolbox.summary())
        )
        tasks = [
            asyncio.create_task(self._send()),
            asyncio.create_task(self._receive()),
            asyncio.create_task(self._work()),
        ]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
            raise ProviderUnavailable("the connection was closed")
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _send(self) -> None:
        while True:  # ends by cancellation together with the session
            kind, data = await self.talk.inbox.get()
            if kind == "audio":
                blob = types.Blob(data=data, mime_type="audio/pcm;rate=16000")
                await self.session.send_realtime_input(audio=blob)
            elif kind == "audio_end":
                await self.session.send_realtime_input(audio_stream_end=True)
            else:
                self.pressed = True
                await self.talk.emit("interrupted")  # typing or a button also stops the voice
                try:
                    await self.session.send_realtime_input(text=data)
                except Exception:
                    self.talk.inbox.put_back((kind, data))  # the next connection will send it
                    raise
                if kind == "text":
                    await self.talk.user_text(" " + data)

    async def _receive(self) -> None:
        empty = 0
        while empty < 3:  # receive() ends after every turn; a closed socket yields nothing
            seen = False
            async for message in self.session.receive():
                seen = True
                await self._handle(message)
            empty = 0 if seen else empty + 1

    async def _handle(self, message) -> None:
        if message.tool_call:
            for call in message.tool_call.function_calls or []:
                self.calls.put_nowait(call)
        if message.tool_call_cancellation:
            self.cancelled.update(message.tool_call_cancellation.ids or [])
        if message.go_away:
            raise ProviderUnavailable("the server asked to reconnect")
        content = message.server_content
        if not content:
            return
        if content.input_transcription and content.input_transcription.text:
            await self.talk.user_text(content.input_transcription.text)
        if content.interrupted:
            await self.talk.emit("interrupted")
        for part in (content.model_turn.parts if content.model_turn else None) or []:
            if part.inline_data and part.inline_data.data:
                self.sounded = True
                await self.talk.send_audio(part.inline_data.data)
        if content.output_transcription and content.output_transcription.text:
            self.agent_text += content.output_transcription.text
            await self.talk.agent_text(content.output_transcription.text)
        if content.turn_complete:
            text, self.agent_text = self.agent_text, ""
            if await self.talk.turn_done(text) and self.calls.empty():
                await self.session.send_realtime_input(text=CORRECTION)

    async def _work(self) -> None:
        """Tools run one by one, outside the receive loop, so interruptions are still heard."""
        while True:  # ends by cancellation together with the session
            call = await self.calls.get()
            if call.id in self.cancelled:
                continue  # cancelled before it started: nothing happened
            if not self._user_started() and not self.sounded:
                result = {"ok": False, "error": "too_early", "message": "Greet the user first."}
                await self._answer(call, result)
                continue
            await self._wait_for_user()  # an answer now would make the model greet again
            if call.id in self.cancelled:
                continue
            result = await self.talk.toolbox.call(call.name, dict(call.args or {}))
            if call.id in self.cancelled:
                await self.session.send_realtime_input(
                    text=f"[The action {call.name} had already run when you were interrupted. "
                    f"Its result: {result}. Take it into account.]"
                )
                continue
            await self._answer(call, result)

    async def _answer(self, call, result: dict) -> None:
        response = types.FunctionResponse(id=call.id, name=call.name, response=result)
        await self.session.send_tool_response(function_responses=[response])

    def _user_started(self) -> bool:
        return self.pressed or self.talk.toolbox.user_started

    async def _wait_for_user(self) -> None:
        """Nothing is done in the CRM before the user has said the first word."""
        for _ in range(MAX_SILENCE_S * 10):
            if self._user_started():
                return
            await asyncio.sleep(0.1)
