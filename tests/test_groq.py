# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
import array
import asyncio
import json

import httpx
import pytest

from voice_agent.tools import Status
from voice_agent.voice import groq_fallback as g
from voice_agent.voice.base import Conversation, ProviderUnavailable


def reply(text="", calls=()):
    tool_calls = [
        {"id": str(i), "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
        for i, (n, a) in enumerate(calls)
    ]
    return httpx.Response(
        200, json={"choices": [{"message": {"content": text, "tool_calls": tool_calls}}]}
    )


async def talk_to(box, events, answers, inputs):
    """Run the provider with scripted HTTP answers until everything is consumed."""
    requests = []

    def handler(request):
        requests.append(request)
        return answers.pop(0) if answers else reply("ok")

    talk = Conversation(box, events, None)
    provider = g.GroqFallback(("k1", "k2"), transport=httpx.MockTransport(handler))
    task = asyncio.create_task(provider.run(talk))
    for item in inputs:
        await asyncio.sleep(0.1)
        talk.push(*item)
    await asyncio.sleep(0.2)
    task.cancel()
    with pytest.raises((asyncio.CancelledError, ProviderUnavailable)):
        await task
    return requests


async def test_dialogue_with_tools(box, crm, events):
    requests = await talk_to(box, events, [
        reply("Hello, who should I add?"),
        reply(calls=[("set_field", {"field": "last_name", "value": "Koval"}), ("request_confirmation", {})]),
        reply("Koval. Save?"),
        reply(calls=[("save_contact", {})]),
        reply("The contact is saved."),
    ], [("text", "Add Koval"), ("text", "yes")])  # fmt: skip
    choices = [json.loads(r.content)["tool_choice"] for r in requests]
    assert choices == ["none", "auto", "auto", "auto", "auto"]  # no tools during the greeting
    assert len(crm.records) == 1
    assert events.of("say")[-1]["text"] == "The contact is saved."


async def test_cough_does_not_swallow_the_answer(box, events):
    p = g.GroqFallback(("k",), transport=httpx.MockTransport(lambda r: reply("Who should I add?")))
    p._history = [{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}]
    talk, noise = Conversation(box, events, None), asyncio.Event()
    noise.set()
    async with httpx.AsyncClient(transport=p._transport) as client:
        await p._answer(client, talk, noise)
        assert p._cut_off and not events.of("say")
        noise.clear()
        await p._answer(client, talk, noise)
    assert not p._cut_off and events.of("say")


async def test_second_key_after_limit(box, events):
    requests = await talk_to(box, events, [httpx.Response(429), reply("Hello")], [])
    assert [r.headers["authorization"] for r in requests] == ["Bearer k1", "Bearer k2"]


async def test_gives_up(box, events, monkeypatch):
    real = asyncio.sleep
    monkeypatch.setattr(asyncio, "sleep", lambda *_: real(0))
    provider = g.GroqFallback(("k",), transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(ProviderUnavailable):
        async with asyncio.timeout(5):
            await provider.run(Conversation(box, events, None))


async def test_no_keys(box, events):
    with pytest.raises(ProviderUnavailable):
        await g.GroqFallback(()).run(Conversation(box, events, None))


def tone(seconds, level):
    n = int(g.RATE * seconds)
    return array.array("h", [level if i % 20 < 10 else -level for i in range(n)]).tobytes()


def feed(detector, pcm):
    return [u for i in range(0, len(pcm), 1280) if (u := detector.feed(pcm[i : i + 1280]))]


def test_speech_detector():
    d = g.SpeechDetector()
    assert not feed(d, tone(1, 50))
    found = feed(d, tone(1, 5000) + tone(1, 50))
    assert len(found) == 1 and 1.5 < len(found[0]) / 2 / g.RATE < 2.2
    assert not feed(d, tone(0.1, 5000) + tone(1, 50)), "a click is not speech"
    assert len(feed(d, tone(45, 5000))) == 2, "endless noise is cut"


def test_history_is_bounded():
    p = g.GroqFallback(("k",))
    p._history = [{"role": "system", "content": "s"}]
    for _ in range(200):
        p._history += [{"role": "user", "content": "u"}, {"role": "assistant", "content": "a"}]
        p._trim()
    assert (
        len(p._history) <= g.MAX_HISTORY
        and p._history[0]["role"] == "system"
        and p._history[1]["role"] == "user"
    )


async def test_pause_inside_a_sentence_keeps_the_values(box, crm, events):
    noise = asyncio.Event()

    def call(i, name, args):
        return {"id": str(i), "function": {"name": name, "arguments": json.dumps(args)}}

    calls = [
        call(1, "open_contact_form", {}),
        call(2, "set_field", {"field": "first_name", "value": "Daniel"}),
        call(3, "set_field", {"field": "last_name", "value": "Wallace"}),
        call(4, "request_confirmation", {}),
    ]
    message = {"choices": [{"message": {"content": "", "tool_calls": calls}}]}
    p = g.GroqFallback(
        ("k",), transport=httpx.MockTransport(lambda r: httpx.Response(200, json=message))
    )
    p._history = [{"role": "system", "content": "s"}, {"role": "user", "content": "Add Daniel"}]
    real, talk = crm.open_form, Conversation(box, events, None)

    async def open_form():
        noise.set()  # the user goes on speaking while the first tool runs
        await real()

    crm.open_form = open_form
    async with httpx.AsyncClient(transport=p._transport) as client:
        await p._answer(client, talk, noise)
    assert (box.values["first_name"], box.values["last_name"]) == ("Daniel", "Wallace")
    assert box.status is Status.EDITING and "Not started" in p._history[-1]["content"]
