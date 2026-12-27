"""WebSocket proxy between the browser and the Gemini Live API."""
import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from websockets import http11
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from . import config, prompts, security

log = logging.getLogger("aiu")
router = APIRouter()

# Audio frames can be large; matches the 100 MiB default of the previous Node proxy
UPSTREAM_MAX_SIZE = 100 * 1024 * 1024

# The browser sends the last question in the URL. The websockets default of 8 KiB per
# request line is tighter than the 16 KiB of headers the previous Node server allowed.
http11.MAX_LINE_LENGTH = 16 * 1024


def _json(message: dict) -> str:
    return json.dumps(message, ensure_ascii=False, separators=(",", ":"))


def client_close_code(code: int | None) -> int:
    """Translate an upstream close code into one that may be sent in a close frame."""
    if code is not None and (1000 <= code <= 1003 or 1007 <= code <= 1014 or 3000 <= code <= 4999):
        return code
    # 1005: the peer closed without giving a code
    return 1000 if code == 1005 else 1011


def _close_reason(reason: str) -> str:
    # Close reasons are limited to 123 bytes
    return reason.encode("utf-8")[:123].decode("utf-8", "ignore")


class Session:
    def __init__(self, client: WebSocket, user_id: int, category: str, is_resume: bool,
                 last_question: str):
        self.client = client
        self.user_id = user_id
        self.category = category
        self.is_resume = is_resume
        self.last_question = last_question
        self.upstream = None  # set once Gemini has been configured

    async def from_client(self) -> None:
        """Forward client frames. Anything sent before Gemini is ready is dropped."""
        while True:
            message = await self.client.receive()
            if message["type"] == "websocket.disconnect":
                return
            data = message.get("text")
            if data is None:
                data = (message.get("bytes") or b"").decode("utf-8", "replace")
            if self.upstream is not None:
                try:
                    await self.upstream.send(data)
                except ConnectionClosed:
                    pass  # to_client reports the close

    async def to_client(self) -> None:
        url = f"{config.GEMINI_WS_URL}?key={config.settings.gemini_api_key}"
        try:
            upstream = await connect(url, max_size=UPSTREAM_MAX_SIZE, close_timeout=5)
        except Exception as err:
            # The message of a connection error can contain the URL, so log only its type
            log.error("Gemini WS connection failed: %s", type(err).__name__)
            await self.client.send_text(
                _json({"type": "proxy_error", "error": "Gemini connection error"})
            )
            await self.client.close(1011, "Gemini connection error")
            return

        try:
            setup, trigger = prompts.build_messages(
                self.user_id, self.category, self.is_resume, self.last_question
            )
            await upstream.send(_json(setup))
            await upstream.send(_json(trigger))
            self.upstream = upstream
            await self.client.send_text(_json({"type": "proxy_status", "status": "connected"}))
            async for message in upstream:
                # Gemini sends JSON in binary frames; the browser expects text
                if isinstance(message, bytes):
                    message = message.decode("utf-8", "replace")
                await self.client.send_text(message)
        except ConnectionClosed:
            log.warning("Gemini WS closed unexpectedly (code %s)", upstream.close_code)
        finally:
            self.upstream = None
            await upstream.close()

        await self.client.close(
            client_close_code(upstream.close_code), _close_reason(upstream.close_reason or "")
        )

    async def run(self) -> None:
        tasks = [asyncio.create_task(self.from_client()), asyncio.create_task(self.to_client())]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            for result in await asyncio.gather(*tasks, return_exceptions=True):
                # A client that hangs up mid-send is normal; anything else is worth knowing
                if isinstance(result, Exception) and not isinstance(
                    result, (WebSocketDisconnect, ConnectionClosed)
                ):
                    log.error("Voice session error: %s", type(result).__name__)


@router.websocket("/api/ws")
async def voice_session(websocket: WebSocket):
    # Accept first so the browser receives the close code and reason
    await websocket.accept()

    def param(name: str) -> str:
        values = websocket.query_params.getlist(name)
        return values[0] if values else ""

    token = param("token")
    if not token:
        await websocket.close(1008, "Auth token missing")
        return
    try:
        user = security.verify_token(token)
    except Exception:
        log.exception("Authentication error")
        user = None
    if not user:
        await websocket.close(1008, "Invalid token")
        return

    session = Session(
        websocket,
        user["id"],
        param("category") or "career",
        param("isResume") == "true",
        param("lastQuestion"),
    )
    await session.run()
