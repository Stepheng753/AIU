"""The voice proxy against a fake Gemini server on localhost."""
import asyncio
import json
import logging
import threading

import pytest
from starlette.websockets import WebSocketDisconnect
from websockets.asyncio.server import serve

from app import config, logs
from app.db import execute
from app.gemini_proxy import client_close_code


class FakeGemini:
    """Speaks binary JSON frames like the real service. Text frames from the client steer it."""

    def __init__(self):
        self.received = []
        self.paths = []
        self.closed = threading.Event()
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    async def _handle(self, socket):
        self.paths.append(socket.request.path)
        try:
            async for message in socket:
                self.received.append(json.loads(message))
                if len(self.received) == 2:
                    await socket.send(b'{"serverContent":{"turnComplete":true}}')
                command = self.received[-1].get("command")
                if command == "echo":
                    await socket.send(json.dumps({"echo": "café"}, ensure_ascii=False).encode())
                elif command == "large":
                    await socket.send(json.dumps({"data": "x" * 3_000_000}).encode())
                elif command == "close":
                    await socket.close(*self.received[-1]["args"])
        finally:
            self.closed.set()

    async def _main(self):
        self.stop = asyncio.Event()
        async with serve(self._handle, "127.0.0.1", 0) as server:
            self.port = server.sockets[0].getsockname()[1]
            self.ready.set()
            await self.stop.wait()

    def _run(self):
        self.loop.run_until_complete(self._main())


@pytest.fixture
def gemini(monkeypatch):
    fake = FakeGemini()
    fake.thread.start()
    assert fake.ready.wait(5)
    monkeypatch.setattr(config, "GEMINI_WS_URL", f"ws://127.0.0.1:{fake.port}/live")
    yield fake
    fake.loop.call_soon_threadsafe(fake.stop.set)
    fake.thread.join(5)


def start(socket):
    """Consume the two messages every successful session opens with."""
    assert socket.receive_json() == {"type": "proxy_status", "status": "connected"}
    assert socket.receive_json() == {"serverContent": {"turnComplete": True}}


def closed_with(socket):
    with pytest.raises(WebSocketDisconnect) as closed:
        socket.receive_text()
    return closed.value.code, closed.value.reason


@pytest.mark.parametrize("query, reason", [("", "Auth token missing"), ("?token=bad", "Invalid token")])
def test_rejects_bad_tokens(client, query, reason):
    with client.websocket_connect(f"/api/ws{query}") as socket:
        assert closed_with(socket) == (1008, reason)


def test_sets_up_the_session_and_forwards_both_ways(api, client, gemini):
    _, token = api.approved_user(name="Ada Lovelace")
    with client.websocket_connect(f"/api/ws?token={token}&category=family") as socket:
        start(socket)
        socket.send_text('{"command":"echo"}')
        # Gemini's binary frame reaches the browser as text
        assert json.loads(socket.receive_text()) == {"echo": "café"}
        socket.send_bytes(b'{"command":"large"}')
        assert len(socket.receive_text()) > 3_000_000

    assert gemini.closed.wait(5), "upstream stays open after the browser leaves"
    assert gemini.paths == ["/live?key=fake-gemini-key"]
    setup, trigger = gemini.received[0]["setup"], gemini.received[1]["clientContent"]
    assert setup["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"] == {"voiceName": "Aoede"}
    instruction = setup["systemInstruction"]["parts"][0]["text"]
    assert "Ada" in instruction and "New Users" in instruction and "{userName}" not in instruction
    assert trigger["turnComplete"] is True
    assert "Greet me by my first name (Ada)" in trigger["turns"][0]["parts"][0]["text"]


def test_returning_user_and_resume_prompts(api, client, gemini):
    _, token = api.approved_user()
    execute("INSERT INTO qa_pairs (user_id, question, answer) VALUES (1, 'First job?', 'Baker')")
    execute("INSERT INTO qa_pairs (user_id, question, answer, category) VALUES (1, 'Rest?', 'Sleep', 'health')")

    with client.websocket_connect(f"/api/ws?token={token}") as socket:
        start(socket)
    instruction = gemini.received[0]["setup"]["systemInstruction"]["parts"][0]["text"]
    assert '- Question: "First job?"\n  Answer: "Baker"' in instruction
    assert 'Category [health]:\n- Q: "Rest?" | A: "Sleep"' in instruction

    gemini.received.clear()
    with client.websocket_connect(f"/api/ws?token={token}&isResume=true&lastQuestion=Why%3F") as socket:
        start(socket)
    assert 'repeat your last question to get my response: "Why?"' in (
        gemini.received[1]["clientContent"]["turns"][0]["parts"][0]["text"]
    )


def test_model_config_is_read_per_connection(api, client, gemini, config_dir):
    _, token = api.approved_user()
    (config_dir / "model_config.yaml").write_text("model: models/changed\n")
    with client.websocket_connect(f"/api/ws?token={token}") as socket:
        start(socket)
    assert gemini.received[0]["setup"]["model"] == "models/changed"


@pytest.mark.parametrize("args, expected", [
    ([1000, "done"], (1000, "done")),
    ([4001, "quota"], (4001, "quota")),
    ([1011, "boom"], (1011, "boom")),
])
def test_forwards_upstream_close(api, client, gemini, args, expected):
    _, token = api.approved_user()
    with client.websocket_connect(f"/api/ws?token={token}") as socket:
        start(socket)
        socket.send_text(json.dumps({"command": "close", "args": args}))
        assert closed_with(socket) == expected


def test_unsendable_close_codes_are_mapped():
    assert client_close_code(1005) == 1000
    assert client_close_code(1006) == 1011
    assert client_close_code(1015) == 1011
    assert client_close_code(None) == 1011
    assert client_close_code(1008) == 1008


def test_upstream_unreachable(api, client, monkeypatch, caplog):
    _, token = api.approved_user()
    monkeypatch.setattr(config, "GEMINI_WS_URL", "ws://127.0.0.1:1/live")
    with client.websocket_connect(f"/api/ws?token={token}") as socket:
        assert socket.receive_json() == {"type": "proxy_error", "error": "Gemini connection error"}
        assert closed_with(socket)[0] == 1011
    assert "fake-gemini-key" not in caplog.text


def test_secrets_are_redacted_from_server_logs():
    record = logging.LogRecord(
        "uvicorn.error", logging.INFO, "", 0, '%s - "WebSocket %s" [accepted]',
        ("127.0.0.1", "/api/ws?token=eyJ.secret&category=a&key=AIzaSecret"), None,
    )
    logs.RedactSecrets().filter(record)
    assert record.getMessage().endswith('/api/ws?token=[redacted]&category=a&key=[redacted]" [accepted]')
