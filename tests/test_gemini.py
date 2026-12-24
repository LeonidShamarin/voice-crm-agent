# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""The Gemini Live layer against a scripted session: no network, no keys."""

import asyncio
from types import SimpleNamespace as NS

import pytest

from voice_agent.voice.base import Conversation, ProviderUnavailable
from voice_agent.voice.gemini_live import GeminiLive, live_config

from .conftest import fill


def content(**kw):
    base = dict.fromkeys(
        (
            "input_transcription",
            "output_transcription",
            "interrupted",
            "model_turn",
            "turn_complete",
        )
    )
    return NS(
        tool_call=None,
        tool_call_cancellation=None,
        go_away=None,
        server_content=NS(**{**base, **kw}),
    )


def said(text):
    return content(output_transcription=NS(text=text))


def heard(text):
    return content(input_transcription=NS(text=text))


def audio(data=b"\1\0"):
    return content(model_turn=NS(parts=[NS(inline_data=NS(data=data))]))


def tool(name, id="1", **args):
    call = NS(id=id, name=name, args=args)
    return NS(
        tool_call=NS(function_calls=[call]),
        tool_call_cancellation=None,
        go_away=None,
        server_content=None,
    )


def cancel(*ids):
    return NS(
        tool_call=None, tool_call_cancellation=NS(ids=list(ids)), go_away=None, server_content=None
    )


class FakeSession:
    def __init__(self, script):
        self.script = script
        self.sent = []
        self.responses = []

    async def send_realtime_input(self, **kw):
        self.sent.append(kw)

    async def send_tool_response(self, function_responses):
        self.responses += function_responses

    async def receive(self):
        while self.script:
            item = self.script.pop(0)
            if callable(item):
                await item()
                continue
            yield item
            if item.server_content and item.server_content.turn_complete:
                return


class FakeClient:
    def __init__(self, session, fail=None):
        self.aio = NS(live=self)
        self.session, self.fail = session, fail

    def connect(self, model, config):
        return self

    async def __aenter__(self):
        if self.fail:
            raise self.fail
        return self.session

    async def __aexit__(self, *a):
        return None


async def play(box, events, script, turns=0):
    session = script if isinstance(script, FakeSession) else FakeSession(script)
    sound = []

    async def send_audio(pcm):
        sound.append(pcm)

    talk = Conversation(box, events, send_audio, turns=turns)
    provider = GeminiLive("k", "m", client_factory=lambda **k: FakeClient(session))
    with pytest.raises(ProviderUnavailable):
        async with asyncio.timeout(5):
            await provider.run(talk)
    return session, sound


async def pause():
    await asyncio.sleep(0.2)


async def test_full_dialogue(box, crm, events):
    session, sound = await play(box, events, [
        heard("Add Koval"), tool("set_field", "1", field="last_name", value="Koval"), pause,
        tool("request_confirmation", "2"), pause, said("Koval. Save?"), audio(), content(turn_complete=True),
        heard("Yes"), tool("save_contact", "3"), pause, said("The contact is saved."), content(turn_complete=True),
    ])  # fmt: skip
    assert [r.response["ok"] for r in session.responses] == [True] * 3
    assert len(crm.records) == 1 and sound == [b"\1\0"]
    assert "correction" not in events.kinds()


async def test_no_tool_before_the_user_speaks(box, crm, events):
    async def still_waiting():
        await pause()
        assert not box.calls and not session.responses

    session = FakeSession([
        said("Hi! Who should I add?"), audio(), tool("open_contact_form", "1"), still_waiting,
        heard("Add Koval"), pause, content(turn_complete=True),
    ])  # fmt: skip
    await play(box, events, session)
    assert box.calls == 1 and session.responses[0].response["ok"]


async def test_tool_instead_of_a_greeting_is_refused(box, events):
    session, _ = await play(box, events, [tool("open_contact_form", "1"), pause])
    assert session.responses[0].response["error"] == "too_early" and not box.calls


async def test_false_claim_is_corrected(box, events):
    session, _ = await play(
        box,
        events,
        [said("I have created "), said("the contact."), content(turn_complete=True), pause],
    )
    assert "correction" in events.kinds()
    assert "NOT saved" in session.sent[-1]["text"]


async def test_corrections_are_limited(box, events):
    script = [
        x for _ in range(6) for x in (said("The contact is saved."), content(turn_complete=True))
    ]
    await play(box, events, script)
    assert events.kinds().count("correction") == 3


async def test_call_cancelled_before_start_does_not_run(box, crm, events):
    await fill(box, last_name="Koval")
    session, _ = await play(box, events, [cancel("7"), tool("cancel", "7"), pause])
    assert crm.form is not None and not session.responses


async def test_call_cancelled_while_running_is_finished_and_reported(box, crm, events):
    await fill(box, last_name="Koval")
    await box.call("request_confirmation")
    box.agent_spoke()

    async def slow():
        await asyncio.sleep(0.15)

    crm.during_save = slow

    async def moment():
        await asyncio.sleep(0.05)

    session, _ = await play(
        box,
        events,
        [
            heard("yes"),
            tool("save_contact", "9"),
            moment,
            cancel("9"),
            content(interrupted=True),
            pause,
            pause,
        ],
    )
    assert len(crm.records) == 1 and not session.responses
    assert (
        "had already run" in session.sent[-1]["text"]
        and "saved_and_verified" in session.sent[-1]["text"]
    )
    assert "interrupted" in events.kinds()


async def test_reconnect_tells_the_state(box, events):
    await fill(box, last_name="Koval")
    session, _ = await play(box, events, [], turns=3)
    assert "Koval" in session.sent[0]["text"] and "restored" in session.sent[0]["text"]


async def test_go_away(box, events):
    message = content()
    message.go_away, message.server_content = NS(time_left="10s"), None
    await play(box, events, [message])


async def test_refused_connection(box, events):
    talk = Conversation(box, events, None)
    provider = GeminiLive(
        "k", "m", client_factory=lambda **k: FakeClient(None, fail=RuntimeError("quota"))
    )
    with pytest.raises(ProviderUnavailable, match="quota"):
        await provider.run(talk)


def test_config():
    c = live_config("uk", "")
    assert c["speech_config"]["language_code"] == "uk-UA" and "Ukrainian" in c["system_instruction"]
    assert all(f["behavior"] == "BLOCKING" for f in c["tools"][0]["function_declarations"])
    assert "+1 is added" in live_config("en", "+1")["system_instruction"]
