"""Tests: cron persistence, streaming, RAG ingest, web search/ingest/SSE token."""

import json
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.scheduler.cron import Scheduler
from hismes.memory.ingest import chunk_text, Ingestor
from hismes.memory.store import MemoryStore
from hismes.web.server import make_handler


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


# ── 1. Cron persistence ──
def test_scheduler_persists_and_reloads(tmp_path):
    path = str(tmp_path / "cron.json")
    seen = []
    s1 = Scheduler(store_path=path, action_resolver=lambda spec: (lambda: None))
    s1.add("daily", 3600, lambda: None, spec={"prompt": "good morning"})
    assert (tmp_path / "cron.json").exists()

    # Scheduler mới: load lại từ đĩa
    s2 = Scheduler(store_path=path,
                   action_resolver=lambda spec: (lambda: seen.append(spec["prompt"])))
    assert s2.load() == 1
    jobs = s2.list()
    assert jobs[0]["name"] == "daily" and jobs[0]["spec"]["prompt"] == "good morning"
    # action khôi phục chạy được
    s2.tick()
    assert seen == ["good morning"]


def test_agent_add_cron_persists(agent):
    agent.add_cron("ping", 10, "kiểm tra hệ thống")
    # Agent mới trên cùng data_dir → cron.json tự load
    a2 = Agent(config=Config(data_dir=agent.config.data_dir, api_key=None))
    try:
        names = [j["name"] for j in a2.scheduler.list()]
        assert "ping" in names
    finally:
        a2.close()


# ── 2. Streaming ──
def test_echo_stream_yields_tokens(agent):
    toks = []
    for t in agent.chat_stream("xin chào thế giới", session="s"):
        toks.append(t)
    assert "".join(toks)  # có nội dung
    assert len(toks) >= 2   # chia nhiều mẩu


def test_stream_emits_tool_events(agent):
    kinds = []
    list(agent.chat_stream("ghi nhớ: tôi thích Python", session="s",
                           on_event=lambda e: kinds.append(e.kind)))
    assert "tool_call" in kinds


# ── 3. RAG ingest ──
def test_chunk_text_splits():
    text = "\n\n".join(f"Đoạn số {i} có nội dung dài. " * 5 for i in range(6))
    chunks = chunk_text(text, chunk_size=200)
    assert len(chunks) >= 3
    assert all(len(c) <= 400 for c in chunks)


def test_ingest_then_recall():
    store = MemoryStore(tempfile.mkdtemp() + "/m.db")
    ing = Ingestor(store)
    res = ing.ingest_text("Hismes dùng SQLite FTS5 cho memory.\n\n"
                          "Provider hỗ trợ OpenRouter và local.", source="doc")
    assert res["chunks"] >= 1
    hits = store.recall("FTS5 memory")
    assert any("FTS5" in m.content for m in hits)


def test_ingest_tools_registered(agent):
    assert agent.tools.get("ingest_text") is not None
    assert agent.tools.get("ingest_file") is not None


# ── 4. Web search / ingest / SSE token ──
@pytest.fixture
def web(agent):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(agent))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}", agent
    srv.shutdown()


def _post(url, obj):
    req = urllib.request.Request(url, data=json.dumps(obj).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode())


def test_web_ingest_endpoint(web):
    base, _ = web
    j = _post(base + "/api/ingest", {"text": "Tài liệu mẫu về Hismes agent.", "source": "t"})
    assert j["chunks"] >= 1


def test_web_search_endpoint(web):
    base, agent = web
    agent.chat("nhớ giúp tôi: bầu trời màu xanh", session="s")
    with urllib.request.urlopen(base + "/api/search?q=" + urllib.parse.quote("bầu trời")) as r:
        hits = json.loads(r.read().decode())
    assert any("bầu trời" in (h.get("content") or "") for h in hits)


def test_web_sse_streams_tokens(web):
    base, _ = web
    url = base + "/api/chat/stream?message=" + urllib.parse.quote("xin chào bạn")
    with urllib.request.urlopen(url, timeout=5) as r:
        raw = r.read().decode()
    assert "event: token" in raw
    assert "event: reply" in raw
