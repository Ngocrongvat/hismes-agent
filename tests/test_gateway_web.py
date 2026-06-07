"""Tests cho gateway routing, Telegram adapter (mock HTTP), và web dashboard."""

import json
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.gateway.base import Gateway, Channel, InboundMessage
from hismes.gateway.telegram import TelegramChannel
from hismes.web.server import make_handler


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


# ── Gateway routing với channel giả lập ──
class FakeChannel(Channel):
    name = "fake"

    def __init__(self):
        self.sent = []

    def send(self, session, text):
        self.sent.append((session, text))

    def poll(self, on_message):
        pass


def test_gateway_routes_and_replies(agent):
    gw = Gateway(agent)
    ch = FakeChannel()
    gw.register(ch)
    gw._handle(InboundMessage("fake", "u1", "xin chào", "fake:u1"))
    assert ch.sent and ch.sent[0][0] == "fake:u1"
    assert "xin chào" in ch.sent[0][1]


def test_gateway_stats(agent):
    gw = Gateway(agent)
    gw.register(FakeChannel())
    assert "fake" in gw.stats()["channels"]


# ── Telegram adapter: chặn _api để không gọi mạng ──
def test_telegram_poll_dispatches(monkeypatch):
    ch = TelegramChannel(token="x")
    updates = {"result": [{
        "update_id": 10,
        "message": {"chat": {"id": 555}, "from": {"id": 7, "username": "bob"}, "text": "hi"},
    }]}

    calls = {"n": 0}

    def fake_api(method, params):
        calls["n"] += 1
        if method == "getUpdates" and calls["n"] == 1:
            return updates
        ch._running = False  # dừng sau vòng đầu
        return {"result": []}

    monkeypatch.setattr(ch, "_api", fake_api)
    got = []
    ch.poll(got.append)
    assert got and got[0].text == "hi"
    assert got[0].session == "telegram:555"
    assert ch._chat_of_session["telegram:555"] == 555


def test_telegram_send_uses_chat_id(monkeypatch):
    ch = TelegramChannel(token="x")
    ch._chat_of_session["telegram:9"] = 9
    sent = {}
    monkeypatch.setattr(ch, "_api", lambda m, p: sent.update(p) or {"ok": True})
    ch.send("telegram:9", "hello")
    assert sent["chat_id"] == 9 and sent["text"] == "hello"


# ── Web dashboard end-to-end ──
@pytest.fixture
def web(agent):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(agent))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    srv.shutdown()


def _get(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.read().decode(), r.status


def _post(url, obj):
    req = urllib.request.Request(url, data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode())


def test_web_index(web):
    html, status = _get(web + "/")
    assert status == 200 and "Hismes Agent" in html


def test_web_stats(web):
    body, _ = _get(web + "/api/stats")
    assert "provider" in json.loads(body)


def test_web_chat_roundtrip(web):
    j = _post(web + "/api/chat", {"message": "ghi nhớ: tôi thích Python", "session": "t"})
    assert "reply" in j
    assert any(e["kind"] == "tool_call" for e in j["events"])


def test_web_chat_empty_rejected(web):
    with pytest.raises(urllib.error.HTTPError) as ei:
        _post(web + "/api/chat", {"message": "  "})
    assert ei.value.code == 400
