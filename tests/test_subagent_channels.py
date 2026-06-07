"""Tests cho subagent (parallel), Signal (poll) và WhatsApp (webhook) adapters."""

import tempfile

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.agent.subagent import SubagentRunner, _depth, MAX_DEPTH
from hismes.gateway.signal import SignalChannel
from hismes.gateway.whatsapp import WhatsAppChannel


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


# ── Subagent ──
def test_spawn_tool_registered(agent):
    assert agent.tools.get("spawn_subagents") is not None


def test_parallel_runs_all_tasks(agent):
    runner = SubagentRunner(agent, max_workers=4)
    tasks = [f"task {i}" for i in range(5)]
    results = runner.run_parallel(tasks)
    assert len(results) == 5
    assert [r.task for r in results] == tasks   # giữ thứ tự input
    assert all(r.error is None for r in results)


def test_spawn_tool_returns_results(agent):
    out = agent.tools.call("spawn_subagents", {"tasks": ["a", "b", "c"]})
    assert len(out["results"]) == 3


def test_subagent_depth_guard(agent):
    # Giả lập đang ở trong subagent → không cho spawn tiếp
    _depth.value = MAX_DEPTH
    try:
        out = agent.tools.call("spawn_subagents", {"tasks": ["x"]})
        assert "error" in out
    finally:
        _depth.value = 0


def test_empty_tasks(agent):
    assert agent.tools.call("spawn_subagents", {"tasks": []})["results"] == []


# ── Signal ──
def test_signal_send_recipient(monkeypatch):
    ch = SignalChannel(base_url="http://x", number="+100")
    sent = {}
    monkeypatch.setattr(ch, "_post", lambda p, payload: sent.update(payload) or {})
    ch.send("signal:+200", "hello")
    assert sent["recipients"] == ["+200"] and sent["message"] == "hello"


def test_signal_receive_parse(monkeypatch):
    ch = SignalChannel(base_url="http://x", number="+100")
    import hismes.gateway.signal as sigmod

    items = [{"envelope": {"source": "+200", "dataMessage": {"message": "hi signal"}}}]

    class FakeResp:
        def __init__(self, data): self._d = data
        def read(self): import json; return json.dumps(self._d).encode()
        def __enter__(self): return self
        def __exit__(self, *a): pass

    calls = {"n": 0}

    def fake_urlopen(url, timeout=0):
        calls["n"] += 1
        if calls["n"] == 1:
            return FakeResp(items)
        ch._running = False
        return FakeResp([])

    monkeypatch.setattr(sigmod.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(sigmod.time, "sleep", lambda s: None)
    got = []
    ch.poll(got.append)
    assert got and got[0].text == "hi signal" and got[0].session == "signal:+200"


# ── WhatsApp ──
def test_whatsapp_webhook_parse():
    ch = WhatsAppChannel(phone_id="P", token="t", verify_token="v")
    body = {"entry": [{"changes": [{"value": {"messages": [
        {"type": "text", "from": "84900", "text": {"body": "chào WA"}},
        {"type": "image", "from": "84900"},   # bỏ qua non-text
    ]}}]}]}
    got = []
    n = ch.handle_webhook(body, got.append)
    assert n == 1
    assert got[0].text == "chào WA" and got[0].session == "whatsapp:84900"


def test_whatsapp_send_payload(monkeypatch):
    ch = WhatsAppChannel(phone_id="P", token="t", verify_token="v")
    import hismes.gateway.whatsapp as wa
    captured = {}

    def fake_urlopen(req, timeout=0):
        import json
        captured["data"] = json.loads(req.data.decode())
        captured["auth"] = req.headers.get("Authorization")

        class R:
            def read(self): return b""
        return R()

    monkeypatch.setattr(wa.urllib.request, "urlopen", fake_urlopen)
    ch.send("whatsapp:84900", "xin chào")
    assert captured["data"]["to"] == "84900"
    assert captured["data"]["text"]["body"] == "xin chào"
    assert captured["auth"] == "Bearer t"
