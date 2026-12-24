# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Web server: the page, the health check and the WebSocket of a session."""

import asyncio
import contextlib
import hmac
import json
import logging
import time
from collections import Counter
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta, timezone
from urllib.parse import urlparse

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright

from .config import ROOT, Settings, load_settings
from .crm.base import CrmError
from .crm.espo import EspoDriver
from .prompts import usual_code
from .screen import screencast
from .session import Outbox, Watch, handle_client, run_providers
from .tools import ToolBox
from .voice.base import Conversation
from .voice.gemini_live import GeminiLive
from .voice.groq_fallback import GroqFallback

log = logging.getLogger("voice_agent")
WEB = ROOT / "web"
BROWSER_ARGS = [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--js-flags=--max-old-space-size=512",
]
BROWSER_MAX_AGE_S = 3600
START_TIMEOUT_S = 60
MAX_AUDIO_BYTES = 32000
MAX_WAITING = 40  # connections that have not said hello yet
MAX_WAITING_PER_IP = 4
HELLO_TIMEOUT_S = 5
CLOSE_TIMEOUT_S = 10
WRONG_CODE_DELAY_S = 1.5
SETTLE_TIMEOUT_S = 60
CSP = (
    "default-src 'self'; img-src 'self' blob:; connect-src 'self' ws: wss:; "
    "style-src 'self'; script-src 'self'; worker-src 'self'; frame-ancestors 'none'"
)


def user_clock(minutes: object) -> Callable[[], datetime]:
    """The time on the user's own clock. minutes is the difference from UTC, sent by the page."""
    known = isinstance(minutes, int | float) and abs(minutes) <= 14 * 60
    zone = timezone(timedelta(minutes=int(minutes))) if known else UTC
    return lambda: datetime.now(zone).replace(tzinfo=None)


class BrowserPool:
    """One Chromium for the whole service, replaced when it is old or broken."""

    def __init__(self):
        self._playwright = None
        self._browser = None
        self._born = 0.0

    async def get(self):
        if self._browser and (
            not self._browser.is_connected() or time.monotonic() - self._born > BROWSER_MAX_AGE_S
        ):
            await self.close()
        if not self._browser:
            try:
                self._playwright = await async_playwright().start()
                self._browser = await self._playwright.chromium.launch(
                    channel="chromium", headless=True, args=BROWSER_ARGS
                )
            except BaseException:
                await self.close()
                raise
            self._born = time.monotonic()
        return self._browser

    async def close(self) -> None:
        browser, playwright = self._browser, self._playwright
        self._browser = self._playwright = None
        with contextlib.suppress(Exception):
            async with asyncio.timeout(CLOSE_TIMEOUT_S):
                if browser:
                    await browser.close()
        with contextlib.suppress(Exception):
            async with asyncio.timeout(CLOSE_TIMEOUT_S):
                if playwright:
                    await playwright.stop()


def default_providers(s: Settings) -> list:
    chain = [
        GeminiLive(k, m, s.default_country_code) for m in s.gemini_models for k in s.gemini_keys
    ]
    if s.groq_keys:
        chain.append(GroqFallback(s.groq_keys, s.default_country_code))
    return chain


@asynccontextmanager
async def espo_session(pool: BrowserPool, s: Settings, on_jpeg):
    crm = EspoDriver(await pool.get(), s.crm_url, s.crm_username, s.crm_password)
    try:
        await crm.start()
        async with screencast(crm.page, on_jpeg):
            yield crm
    finally:
        try:
            async with asyncio.timeout(CLOSE_TIMEOUT_S):
                await crm.close()
        except Exception:  # a browser that hangs must not be given to the next visitor
            log.warning("the CRM page did not close, the browser is replaced")
            await pool.close()


def create_app(
    settings: Settings | None = None,
    providers: Callable[[Settings], list] = default_providers,
    crm_session=espo_session,
) -> FastAPI:
    s = settings or load_settings()
    pool = BrowserPool()
    busy = asyncio.Lock()
    day = {"date": "", "count": 0}
    waiting: Counter[str] = Counter()

    @asynccontextmanager
    async def lifespan(_app):
        yield
        await pool.close()

    app = FastAPI(title=s.title, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    app.add_middleware(GZipMiddleware, minimum_size=2000)  # the 3D model and library

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/health")
    async def health():
        return {"ok": True, "busy": busy.locked()}

    @app.get("/config")
    async def config():
        return JSONResponse(
            {"title": s.title, "languages": s.languages, "code_required": bool(s.access_code)}
        )

    @app.get("/")
    async def index():
        return FileResponse(WEB / "index.html")

    app.mount("/static", StaticFiles(directory=WEB), name="static")

    def refuse(ws: WebSocket, hello: dict) -> str | None:
        if s.access_code and not hmac.compare_digest(
            str(hello.get("code", "")).encode(), s.access_code.encode()
        ):
            return "bad_code"
        if hello.get("language") not in s.languages:
            return "bad_language"
        today = time.strftime("%Y-%m-%d")
        if day["date"] != today:
            day.update(date=today, count=0)
        if day["count"] >= s.sessions_per_day:
            return "daily_limit"
        if busy.locked():
            return "busy"
        return None

    def crowded(ip: str) -> bool:
        return waiting[ip] >= MAX_WAITING_PER_IP or waiting.total() >= MAX_WAITING

    @app.websocket("/ws")
    async def ws(ws: WebSocket):
        # The proxy adds the real address at the end, everything before it can be forged.
        forwarded = ws.headers.get("x-forwarded-for", "").rsplit(",", 1)[-1].strip()
        ip = forwarded or (ws.client.host if ws.client else "")
        origin = ws.headers.get("origin", "")
        ours = s.public_origin or f"{urlparse(origin).scheme}://{ws.headers.get('host')}"
        if not origin or origin != ours or crowded(ip):
            await ws.close(code=1008)
            return
        waiting[ip] += 1
        try:
            hello = await greet(ws)
        finally:
            waiting[ip] -= 1
            if not waiting[ip]:
                del waiting[ip]
        if hello is None:
            return
        async with busy:
            day["count"] += 1
            try:
                await session(ws, hello["language"], user_clock(hello.get("utc_offset")))
            except (WebSocketDisconnect, ConnectionError):
                pass
            with contextlib.suppress(RuntimeError, WebSocketDisconnect):
                await ws.close()

    async def greet(ws: WebSocket) -> dict | None:
        """The first message with the access code. None means the connection was refused."""
        await ws.accept()
        try:
            async with asyncio.timeout(HELLO_TIMEOUT_S):
                hello = json.loads(await ws.receive_text())
            if not isinstance(hello, dict):
                raise ValueError
        except (TimeoutError, ValueError, KeyError, WebSocketDisconnect):
            with contextlib.suppress(RuntimeError):
                await ws.close(code=1008)
            return None
        if reason := refuse(ws, hello):
            if reason == "bad_code":
                await asyncio.sleep(WRONG_CODE_DELAY_S)
            with contextlib.suppress(RuntimeError, WebSocketDisconnect):
                await ws.send_json({"type": "ended", "reason": reason})
                await ws.close()
            return None
        return hello

    async def session(ws: WebSocket, language: str, now) -> None:
        outbox = Outbox(ws.send_text, ws.send_bytes)
        watch = Watch(s.session_limit_s, s.idle_limit_s)

        async def emit(kind: str, **data) -> None:
            if kind in ("user", "tool"):
                watch.touch()
            if kind == "provider_lost":
                log.warning("provider %s lost: %s", data["name"], data["reason"])
                data.pop("reason")  # may contain technical details
            await outbox.emit(kind, **data)

        sender = asyncio.create_task(outbox.run())
        try:
            await emit("status", text="opening_crm")
            async with contextlib.AsyncExitStack() as stack:
                try:
                    async with asyncio.timeout(START_TIMEOUT_S):
                        crm = await stack.enter_async_context(crm_session(pool, s, outbox.frame))
                except (CrmError, PlaywrightError, TimeoutError):
                    log.exception("CRM did not open")
                    await emit("ended", reason="crm_down")
                    return
                toolbox = ToolBox(
                    crm,
                    emit,
                    country_code=usual_code(language, s.default_country_code),
                    now=now,
                )
                talk = Conversation(toolbox, emit, outbox.audio, language)
                await emit("ready", crm_url=s.crm_link, crm_login=not s.crm_username)
                await toolbox.emit_state()
                await converse(ws, talk, watch, sender)
        finally:
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)
            with contextlib.suppress(Exception):  # a page that stopped reading must not hold us
                async with asyncio.timeout(5):
                    await outbox.flush()

    async def converse(ws: WebSocket, talk: Conversation, watch: Watch, sender) -> None:
        """Run until someone ends it. The reason is sent after a running save has finished."""

        async def listen() -> str:
            while True:  # ends when the page disconnects or the session is cancelled
                message = await ws.receive()
                if message["type"] == "websocket.disconnect":
                    raise WebSocketDisconnect
                if (pcm := message.get("bytes")) is not None:
                    if len(pcm) <= MAX_AUDIO_BYTES and len(pcm) % 2 == 0:
                        talk.push("audio", pcm)
                    continue
                try:
                    data = json.loads(message.get("text") or "{}")
                except ValueError:
                    continue
                if isinstance(data, dict):
                    watch.touch()
                    if not handle_client(data, talk, talk.toolbox):
                        return "stopped"

        async def limit() -> str:
            while not (reason := watch.expired()):
                await asyncio.sleep(1)
            return reason

        async def talking() -> str:
            await run_providers(providers(s), talk)
            return "no_provider"

        tasks = [asyncio.create_task(x()) for x in (listen, limit, talking)]
        reason = None
        try:
            done, _ = await asyncio.wait([*tasks, sender], return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                error = task.exception()
                if isinstance(error, WebSocketDisconnect | ConnectionError) or task is sender:
                    reason = None
                    break
                if error:
                    log.error("session failed", exc_info=error)
                reason = "error" if error else task.result()
        finally:
            talk.toolbox.closing = True
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            # Let an action that has already started finish before the browser is closed.
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(SETTLE_TIMEOUT_S):
                    await talk.toolbox.close()
        if reason:
            await talk.toolbox.emit_state()
            await talk.emit("ended", reason=reason)

    return app
