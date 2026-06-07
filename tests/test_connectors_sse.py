"""Tests cho WebSocket codec, Discord/Slack message parsing, và SSE streaming."""

import json
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.connectors.ws import accept_key, WebSocketClient, OP_TEXT
from hismes.gateway.discord import DiscordChannel
from hismes.gateway.slack import SlackChannel
from hismes.web.server import make_handler


# ── WebSocket frame codec ──
def test_accept_key_rfc_vector():
    # Test vector chuẩn RFC 6455 section 1.3
    assert accept_key("dGhlIHNhbXBsZSBub25jZQ==") == "s3pPLMBiTxaQ9kYGzzhZRbK+xOo="


def test_frame_roundtrip_via_loopback():
    """Mã hóa client frame rồi tự giải mã để kiểm tra masking + length."""
    c = WebSocketClient("ws://x/")
    payloads = ["hi", "x" * 200, "y" * 70000, "tiếng Việt ✅"]
    for text in payloads:
        captured = bytearray()
        c.sock = type("S", (), {"sendall": lambda self, b: captured.extend(b)})()
        c._send_frame(OP_TEXT, text.encode())
        # Đưa bytes đã gửi vào buffer của một client khác để recv
        d = WebSocketClient("ws://x/")
        d.sock = type("S", (), {"recv": lambda self, n: b""})()
        d._buf = bytes(captured)
        op, data = d.recv()
        assert op == OP_TEXT
        assert data.decode() == text


# ── Discord parsing: chặn WS bằng fake ──
class _FakeWS:
    def __init__(self, events):
        self._events = list(events)
        self.sent = []

    def connect(self):
        pass

    def send_json(self, obj):
        self.sent.append(obj)

    def recv_json(self):
        return self._events.pop(0) if self._events else None

    def close(self):
        pass


def test_discord_message_dispatch(monkeypatch):
    ch = DiscordChannel(token="t")
    events = [
        {"op": 10, "d": {"heartbeat_interval": 45000}},               # HELLO
        {"op": 0, "s": 1, "t": "READY", "d": {"user": {"id": "BOT"}}},
        {"op": 0, "s": 2, "t": "MESSAGE_CREATE",
         "d": {"content": "xin chào", "channel_id": "C1",
               "author": {"id": "U9", "username": "alice"}}},
        {"op": 0, "s": 3, "t": "MESSAGE_CREATE",                       # tin của bot → bỏ
         "d": {"content": "echo", "channel_id": "C1",
               "author": {"id": "BOT", "bot": True}}},
        None,  # đóng
    ]
    monkeypatch.setattr("hismes.gateway.discord.WebSocketClient", lambda *a, **k: _FakeWS(events))
    monkeypatch.setattr("hismes.gateway.discord.threading.Thread",
                        lambda *a, **k: type("T", (), {"start": lambda self: None,
                                                       "daemon": True})())
    got = []
    ch.poll(got.append)
    assert len(got) == 1
    assert got[0].text == "xin chào" and got[0].session == "discord:C1"


def test_discord_identify_sent(monkeypatch):
    ch = DiscordChannel(token="secret")
    fake = _FakeWS([{"op": 10, "d": {"heartbeat_interval": 45000}}, None])
    monkeypatch.setattr("hismes.gateway.discord.WebSocketClient", lambda *a, **k: fake)
    monkeypatch.setattr("hismes.gateway.discord.threading.Thread",
                        lambda *a, **k: type("T", (), {"start": lambda self: None})())
    ch.poll(lambda m: None)
    identify = [s for s in fake.sent if s.get("op") == 2]
    assert identify and identify[0]["d"]["token"] == "secret"


# ── Slack parsing ──
def test_slack_message_dispatch(monkeypatch):
    ch = SlackChannel(app_token="xapp", bot_token="xoxb")
    monkeypatch.setattr(ch, "_web", lambda m, t, p: {
        "auth.test": {"user_id": "BOT"},
        "apps.connections.open": {"url": "wss://x"},
    }.get(m, {"ok": True}))
    envs = [
        {"type": "hello"},
        {"type": "events_api", "envelope_id": "e1",
         "payload": {"event": {"type": "message", "text": "hi", "channel": "C2", "user": "U1"}}},
        {"type": "events_api", "envelope_id": "e2",          # tin bot → bỏ
         "payload": {"event": {"type": "message", "text": "x", "channel": "C2", "user": "BOT"}}},
        None,
    ]
    fake = _FakeWS(envs)
    monkeypatch.setattr("hismes.gateway.slack.WebSocketClient", lambda *a, **k: fake)
    got = []
    ch.poll(got.append)
    assert len(got) == 1 and got[0].text == "hi" and got[0].session == "slack:C2"
    # Đã ack envelope
    assert any(s.get("envelope_id") == "e1" for s in fake.sent)


# ── SSE streaming ──
@pytest.fixture
def web():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(a))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    srv.shutdown()
    a.close()


def test_sse_stream_emits_reply(web):
    url = web + "/api/chat/stream?message=" + urllib.parse.quote("ghi nhớ: tôi thích Python")
    with urllib.request.urlopen(url, timeout=5) as r:
        assert "text/event-stream" in r.headers.get("Content-Type", "")
        raw = r.read().decode()
    assert "event: reply" in raw
    assert "event: event" in raw          # có ít nhất 1 tool event
    assert "tool_call" in raw
