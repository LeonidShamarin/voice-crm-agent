# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
import asyncio
import struct
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from voice_agent.app import create_app
from voice_agent.config import Settings, load_settings
from voice_agent.crm.base import CrmError
from voice_agent.session import Outbox, Watch, run_providers
from voice_agent.voice.base import Conversation, ProviderUnavailable

from .conftest import FakeCrm

HEADERS = {"origin": "http://testserver"}


class Echo:
    """A provider that saves a contact when told so, following the same tool rules."""

    name = "echo"

    async def run(self, talk):
        while True:
            kind, data = await talk.inbox.get()
            if kind == "audio":
                await talk.send_audio(data)
            elif kind == "text":
                await talk.user_text(data)
                await talk.toolbox.call("set_field", {"field": "last_name", "value": data})
                await talk.toolbox.call("request_confirmation")
            elif kind == "note":
                await talk.toolbox.call("save_contact")


def make(crm=None, fail=False, **settings):
    crm = crm or FakeCrm()

    @asynccontextmanager
    async def crm_session(pool, s, on_jpeg):
        if fail:
            raise CrmError("down")
        on_jpeg(b"jpeg")
        yield crm

    return TestClient(create_app(Settings(**settings), lambda s: [Echo()], crm_session)), crm


def until(ws, kind):
    for _ in range(50):
        m = ws.receive()
        if m.get("text") and f'"type": "{kind}"' in m["text"]:
            import json

            return json.loads(m["text"])
    raise AssertionError(f"no {kind}")


def test_pages():
    client, _ = make(access_code="x")
    assert client.get("/health").json() == {"ok": True, "busy": False}
    assert client.get("/config").json()["code_required"] is True
    r = client.get("/")
    assert r.status_code == 200 and "script-src 'self'" in r.headers["content-security-policy"]
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/../src/voice_agent/app.py").status_code == 404


def test_session_with_button_confirmation():
    client, crm = make()
    with client.websocket_connect("/ws", headers=HEADERS) as ws:
        ws.send_json({"type": "start", "language": "en"})
        until(ws, "ready")
        ws.send_json({"type": "confirm"})  # nothing to confirm yet, must be ignored
        ws.send_json({"type": "text", "text": "Koval"})
        for _ in range(20):
            if (seen := until(ws, "state"))["status"] == "confirming":
                break
        ws.send_json({"type": "confirm", "version": seen["version"]})
        for _ in range(20):
            if (s := until(ws, "state"))["status"] == "saved":
                break
        assert s["record_id"] == "id1"
        ws.send_json({"type": "stop"})
        assert until(ws, "ended")["reason"] == "stopped"
    assert crm.records["id1"]["last_name"] == "Koval"


def test_audio_goes_both_ways_and_garbage_is_ignored():
    client, _ = make()
    with client.websocket_connect("/ws", headers=HEADERS) as ws:
        ws.send_json({"type": "start", "language": "en"})
        until(ws, "ready")
        ws.send_text("not json")
        ws.send_text("[1]")
        ws.send_bytes(b"\0" * 32001)
        ws.send_bytes(b"\5\0\6\0")
        for _ in range(20):
            m = ws.receive()
            if m.get("bytes") and m["bytes"][0] == 1:
                break
        assert m["bytes"] == struct.pack("<BxH", 1, 0) + b"\5\0\6\0"
        ws.send_json({"type": "stop"})
        until(ws, "ended")  # leaving in the middle of a session is a race in the test client


@pytest.mark.parametrize(("hello", "reason"), [
    ({"language": "en", "code": "wrong"}, "bad_code"), ({"language": "en"}, "bad_code"),
    ({"language": "fr", "code": "ключ"}, "bad_language"),
])  # fmt: skip
def test_refused(hello, reason):
    client, _ = make(access_code="ключ")
    with client.websocket_connect("/ws", headers=HEADERS) as ws:
        ws.send_json(hello)
        assert ws.receive_json() == {"type": "ended", "reason": reason}


def test_one_session_at_a_time():
    client, _ = make()
    with client, client.websocket_connect("/ws", headers=HEADERS) as first:
        first.send_json({"language": "en"})
        until(first, "ready")
        with client.websocket_connect("/ws", headers=HEADERS) as second:
            second.send_json({"language": "en"})
            assert second.receive_json()["reason"] == "busy"


def test_daily_limit():
    client, _ = make(sessions_per_day=0)
    with client.websocket_connect("/ws", headers=HEADERS) as ws:
        ws.send_json({"language": "en"})
        assert ws.receive_json()["reason"] == "daily_limit"


def test_foreign_site_cannot_connect():
    client, _ = make()
    for headers in ({"origin": "https://evil.example"}, {}):
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect("/ws", headers=headers) as ws,
        ):
            ws.receive_json()


def test_crm_down():
    client, _ = make(fail=True)
    with client.websocket_connect("/ws", headers=HEADERS) as ws:
        ws.send_json({"language": "en"})
        assert until(ws, "ended")["reason"] == "crm_down"


def test_idle_session_ends():
    client, _ = make(idle_limit_s=0)
    with client.websocket_connect("/ws", headers=HEADERS) as ws:
        ws.send_json({"language": "en"})
        assert until(ws, "ended")["reason"] == "idle"


def test_watch():
    now = [0.0]
    w = Watch(100, 10, clock=lambda: now[0])
    now[0] = 9
    assert w.expired() is None
    w.touch()
    now[0] = 18
    assert w.expired() is None
    now[0] = 19
    assert w.expired() == "idle"
    w.touch()
    now[0] = 100
    assert w.expired() == "session_limit"


async def test_outbox_drops_stale_audio_and_old_frames():
    texts, blobs = [], []

    async def send_text(x):
        texts.append(x)

    async def send_bytes(x):
        blobs.append(x)

    out = Outbox(send_text, send_bytes)
    await out.audio(b"old!")
    out.frame(b"1")
    out.frame(b"2")
    await out.emit("interrupted")
    await out.audio(b"new!")
    task = asyncio.create_task(out.run())
    await asyncio.sleep(0.05)
    task.cancel()
    assert blobs == [struct.pack("<BxH", 1, 1) + b"new!", struct.pack("<BxH", 2, 0) + b"2"]
    assert '"turn": 1' in texts[0]


async def test_provider_chain(box, events):
    used = []

    class P:
        def __init__(self, name):
            self.name = name

        async def run(self, talk):
            used.append(self.name)
            raise ProviderUnavailable("x")

    async with asyncio.timeout(5):
        await run_providers([P("a"), P("b")], Conversation(box, events, None))
    assert used == ["a", "b"]


async def test_provider_switches_are_bounded(box, events, monkeypatch):
    monkeypatch.setattr("voice_agent.session.STABLE_S", -1)  # every connection looks stable
    runs = []

    class P:
        name = "p"

        async def run(self, talk):
            runs.append(1)
            raise ProviderUnavailable("x")

    async with asyncio.timeout(5):
        await run_providers([P()], Conversation(box, events, None))
    assert len(runs) == 10


async def test_words_are_not_pushed_out_by_audio(box, events):
    talk = Conversation(box, events, None)
    talk.push("text", "the last name is Kovalenko")
    for i in range(1000):
        talk.push("audio", i)
    assert await talk.inbox.get() == ("text", "the last name is Kovalenko")
    assert await talk.inbox.get() == ("audio", 600)
    talk.inbox.put_back(("note", "x"))
    talk.inbox.clear_audio()
    assert await talk.inbox.get() == ("note", "x")


def test_finish_during_a_save_reports_the_true_result():
    crm = FakeCrm()

    async def slow():
        await asyncio.sleep(0.4)

    crm.during_save = slow
    client, _ = make(crm)
    with client.websocket_connect("/ws", headers=HEADERS) as ws:
        ws.send_json({"language": "en"})
        until(ws, "ready")
        ws.send_json({"type": "text", "text": "Koval"})
        while (seen := until(ws, "state"))["status"] != "confirming":
            pass
        ws.send_json({"type": "confirm", "version": seen["version"]})
        while until(ws, "state")["status"] != "saving":
            pass
        ws.send_json({"type": "stop"})
        assert until(ws, "state")["status"] == "saved"
        assert until(ws, "ended")["reason"] == "stopped"


def test_no_provider_left():
    @asynccontextmanager
    async def crm_session(pool, s, on_jpeg):
        yield FakeCrm()

    client = TestClient(create_app(Settings(), lambda s: [], crm_session))
    with client.websocket_connect("/ws", headers=HEADERS) as ws:
        ws.send_json({"language": "en"})
        assert until(ws, "ended")["reason"] == "no_provider"


def test_public_origin():
    client, _ = make(public_origin="https://demo.example.com", sessions_per_day=0)
    with client.websocket_connect("/ws", headers={"origin": "https://demo.example.com"}) as ws:
        ws.send_json({"language": "en"})
        assert ws.receive_json()["reason"] == "daily_limit"
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws", headers=HEADERS) as ws:
        ws.receive_json()


def test_public_demo_gets_no_local_password(monkeypatch):
    monkeypatch.setenv("ESPO_USERNAME", "admin")
    monkeypatch.setenv("ESPO_PASSWORD", "secret")
    monkeypatch.setenv("PROFILE", "public_demo")
    s = load_settings()
    assert (s.crm_username, s.crm_password) == ("", "")
    monkeypatch.setenv("PROFILE", "portfolio")
    assert load_settings().crm_password == "secret"
