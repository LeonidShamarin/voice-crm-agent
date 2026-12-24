# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Stage 0 probe: does Gemini Live call our tools from text and from speech?

Usage: python scripts/probe_gemini_live.py text|voice [model] [wav]
"""

import asyncio
import os
import sys
import time
import wave
from pathlib import Path

import truststore
from dotenv import dotenv_values
from google import genai
from google.genai import types

KEYS_FILE = Path(os.environ.get("AI_KEYS_FILE", ".env"))
KEY_NAMES = ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")
TURN_TIMEOUT_S = 40
MAX_MESSAGES = 2000

SYSTEM = (
    "You fill in a CRM contact form by calling tools. Call set_field once per value the user "
    "gives. Never say a value is entered before the tool returned ok. Keep answers short."
)
TOOLS = [
    {
        "function_declarations": [
            {
                "name": "set_field",
                "description": "Fill one field of the contact form.",
                "behavior": "BLOCKING",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "field": {
                            "type": "STRING",
                            "enum": ["first_name", "last_name", "email", "phone"],
                        },
                        "value": {"type": "STRING"},
                    },
                    "required": ["field", "value"],
                },
            }
        ]
    }
]
CONFIG = {
    "response_modalities": ["AUDIO"],
    "system_instruction": SYSTEM,
    "tools": TOOLS,
    "input_audio_transcription": {},
    "output_audio_transcription": {},
}


async def send_wav(session, path: str) -> float:
    with wave.open(path) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
        pcm = w.readframes(w.getnframes())
    step = 3200  # 100 ms
    for i in range(0, len(pcm), step):
        blob = types.Blob(data=pcm[i : i + step], mime_type="audio/pcm;rate=16000")
        await session.send_realtime_input(audio=blob)
        await asyncio.sleep(0.1)
    ended = time.monotonic()
    silence = types.Blob(data=b"\0" * step, mime_type="audio/pcm;rate=16000")
    for _ in range(15):  # real microphones keep streaming, VAD needs the silence
        await session.send_realtime_input(audio=silence)
        await asyncio.sleep(0.1)
    return ended


async def probe(key: str, model: str, mode: str, wav: str) -> dict:
    client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
    out = {"calls": [], "heard": "", "said": "", "audio_bytes": 0, "first_s": None}
    async with client.aio.live.connect(model=model, config=CONFIG) as session:
        started = time.monotonic()
        sender = None
        if mode == "text":
            await session.send_realtime_input(
                text="Create a contact: Anna Koval, email anna.koval@example.com"
            )
        else:
            sender = asyncio.create_task(send_wav(session, wav))
        seen = 0
        done = False
        async with asyncio.timeout(TURN_TIMEOUT_S):
            while not done and seen < MAX_MESSAGES:
                async for msg in session.receive():
                    seen += 1
                    if msg.tool_call:
                        replies = []
                        for fc in msg.tool_call.function_calls:
                            out["calls"].append((fc.name, dict(fc.args or {})))
                            replies.append(
                                types.FunctionResponse(
                                    id=fc.id, name=fc.name, response={"result": "ok"}
                                )
                            )
                        await session.send_tool_response(function_responses=replies)
                    sc = msg.server_content
                    if not sc:
                        continue
                    if sc.input_transcription and sc.input_transcription.text:
                        out["heard"] += sc.input_transcription.text
                    if sc.output_transcription and sc.output_transcription.text:
                        out["said"] += sc.output_transcription.text
                    for part in (sc.model_turn.parts if sc.model_turn else None) or []:
                        if part.inline_data:
                            if out["first_s"] is None:
                                out["first_s"] = round(time.monotonic() - started, 2)
                            out["audio_bytes"] += len(part.inline_data.data)
                    if sc.turn_complete and out["calls"] and out["audio_bytes"]:
                        done = True
                        break
        if sender:
            ended = await sender
            out["first_after_speech_s"] = round(started + (out["first_s"] or 0) - ended, 2)
    return out


async def main() -> int:
    truststore.inject_into_ssl()
    sys.stdout.reconfigure(encoding="utf-8")
    mode = sys.argv[1] if len(sys.argv) > 1 else "text"
    model = sys.argv[2] if len(sys.argv) > 2 else "gemini-4-live"
    wav = sys.argv[3] if len(sys.argv) > 3 else ".artifacts/probe.wav"
    values = dotenv_values(KEYS_FILE)
    for name in KEY_NAMES:
        if not values.get(name):
            continue
        try:
            print(model, mode, name, await probe(values[name], model, mode, wav))
            return 0
        except (RecursionError, MemoryError):
            raise
        except Exception as e:  # noqa: BLE001 - a probe reports and tries the next key
            print(model, mode, name, "FAILED", type(e).__name__, str(e)[:300])
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
