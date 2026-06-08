"""Tests cho session management, health/doctor, usage tracking, .env autoload."""

import json
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from hismes.config import Config, _load_dotenv
from hismes.agent.core import Agent
from hismes.memory.store import MemoryStore
from hismes.web.server import make_handler


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


# ── Session management ──
def test_sessions_listed_by_recency():
    s = MemoryStore(tempfile.mkdtemp() + "/m.db")
    s.log_message("a", "user", "x")
    s.log_message("b", "user", "y")
    s.log_message("b", "assistant", "z")
    sess = s.sessions()
    assert sess[0]["session"] == "b" and sess[0]["messages"] == 2
    assert {x["session"] for x in sess} == {"a", "b"}


def test_delete_session():
    s = MemoryStore(tempfile.mkdtemp() + "/m.db")
    s.log_message("a", "user", "x")
    s.log_message("a", "user", "y")
    assert s.delete_session("a") == 2
    assert s.sessions() == []


def test_agent_sessions(agent):
    agent.chat("hi", session="demo")
    assert any(x["session"] == "demo" for x in agent.store.sessions())


# ── Health / doctor ──
def test_health_structure(agent):
    h = agent.health()
    assert "ok" in h and "problems" in h and "checks" in h
    assert h["checks"]["tools"] >= 200
    assert h["checks"]["skills"] >= 85


def test_health_flags_echo(agent):
    # EchoProvider → không "configured"
    h = agent.health()
    assert not h["checks"]["provider"]["configured"]
    assert any("LLM" in p for p in h["problems"])


# ── Usage tracking ──
def test_usage_accumulates(agent):
    before = agent.usage["llm_calls"]
    agent.chat("xin chào", session="u")
    assert agent.usage["llm_calls"] > before
    assert agent.usage["prompt_tokens"] > 0


def test_usage_in_stats(agent):
    agent.chat("hi", session="u2")
    assert "usage" in agent.stats()
    assert agent.stats()["usage"]["llm_calls"] >= 1


# ── .env autoload ──
def test_dotenv_autoload(tmp_path, monkeypatch):
    import hismes.config as cfg
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("HISMES_TEST_VAR=hello\n", encoding="utf-8")
    monkeypatch.setattr(cfg, "_dotenv_loaded", False)
    import os
    os.environ.pop("HISMES_TEST_VAR", None)
    cfg._load_dotenv()
    assert os.environ.get("HISMES_TEST_VAR") == "hello"


def test_dotenv_no_override(tmp_path, monkeypatch):
    import hismes.config as cfg
    import os
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("HISMES_KEEP=fromfile\n", encoding="utf-8")
    monkeypatch.setattr(cfg, "_dotenv_loaded", False)
    os.environ["HISMES_KEEP"] = "fromenv"
    try:
        cfg._load_dotenv()
        assert os.environ["HISMES_KEEP"] == "fromenv"   # không ghi đè
    finally:
        os.environ.pop("HISMES_KEEP", None)


# ── Web endpoints ──
def test_web_sessions_and_health(agent):
    agent.chat("hi", session="w")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(agent))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/sessions", timeout=5) as r:
            sessions = json.loads(r.read().decode())
        assert any(s["session"] == "w" for s in sessions)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5) as r:
            health = json.loads(r.read().decode())
        assert "checks" in health
    finally:
        srv.shutdown()
