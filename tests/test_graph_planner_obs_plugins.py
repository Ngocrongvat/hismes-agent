"""Tests: memory graph/linking, planner, tracing, plugin system."""

import json
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.memory.store import MemoryStore
from hismes.memory.embeddings import HashingEmbedder
from hismes.memory.graph import MemoryGraph
from hismes.agent.planner import Planner, _heuristic_steps
from hismes.obs.tracer import Tracer
from hismes.web.server import make_handler


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


# ── 1. Memory graph ──
def test_link_and_related():
    store = MemoryStore(tempfile.mkdtemp() + "/m.db")
    a = store.remember("Hà Nội là thủ đô Việt Nam")
    b = store.remember("Việt Nam ở Đông Nam Á")
    store.link(a, b, relation="related", weight=0.8)
    rel = store.related(a)
    assert any(m.id == b for m in rel)
    # liên kết 'related' hai chiều
    assert any(m.id == a for m in store.related(b))


def test_auto_link_by_similarity():
    store = MemoryStore(tempfile.mkdtemp() + "/m.db", embedder=HashingEmbedder())
    a = store.remember("Python là ngôn ngữ lập trình")
    graph = MemoryGraph(store, threshold=0.2)
    b = store.remember("Python rất phổ biến cho lập trình")
    n = graph.auto_link(b, "Python rất phổ biến cho lập trình")
    assert n >= 1
    assert store.link_count() >= 1


def test_graph_tools_registered(agent):
    assert agent.tools.get("remember_linked") is not None
    assert agent.tools.get("related_memories") is not None


def test_remember_linked_tool(agent):
    agent.store.remember("Mặt trời mọc ở hướng đông")
    out = agent.tools.call("remember_linked", {"content": "Mặt trời lặn ở hướng tây"})
    assert "id" in out and "auto_links" in out


# ── 2. Planner ──
def test_heuristic_steps_numbered():
    steps = _heuristic_steps("1. làm A\n2. làm B\n3. làm C")
    assert steps == ["làm A", "làm B", "làm C"]


def test_heuristic_steps_separators():
    steps = _heuristic_steps("nghiên cứu thị trường và viết báo cáo sau đó gửi email")
    assert len(steps) >= 3


def test_planner_executes_all_steps(agent):
    pr = Planner(agent).execute("bước một và bước hai và bước ba")
    assert len(pr.steps) == 3
    assert len(pr.outputs) == 3
    assert pr.summary


def test_plan_tool_registered_and_runs(agent):
    out = agent.tools.call("plan_and_execute", {"goal": "việc A và việc B"})
    assert len(out["steps"]) == 2 and len(out["outputs"]) == 2


# ── 3. Tracing ──
def test_tracer_records_span():
    t = Tracer()
    with t.span("op", kind="tool", x=1) as sp:
        pass
    assert sp.ms is not None and sp.error is None
    assert t.stats()["spans"] == 1
    assert t.recent()[0]["name"] == "op"


def test_tracer_captures_error():
    t = Tracer()
    with pytest.raises(ValueError):
        with t.span("boom", kind="tool"):
            raise ValueError("x")
    assert t.stats()["errors"] == 1


def test_agent_chat_produces_traces(agent):
    agent.chat("ghi nhớ: trời xanh", session="s")
    st = agent.tracer.stats()
    assert st["spans"] >= 1
    assert "llm" in st["by_kind"] or "tool" in st["by_kind"]


# ── 4. Plugin system ──
def test_example_plugin_loaded(agent):
    # plugins/example_plugin.py ở repo root được nạp
    assert "example_plugin" in agent.plugins
    assert agent.tools.get("reverse_text") is not None
    assert agent.tools.get("word_count") is not None


def test_plugin_tools_work(agent):
    assert agent.tools.call("reverse_text", {"text": "abc"})["reversed"] == "cba"
    assert agent.tools.call("word_count", {"text": "một hai ba"})["words"] == 3


def test_custom_plugin_dir(tmp_path):
    (tmp_path / "plugins").mkdir()
    (tmp_path / "plugins" / "myplug.py").write_text(
        "from hismes.tools.registry import tool\n"
        "@tool('shout', 'in hoa', {'type':'object','properties':{'t':{'type':'string'}},'required':['t']})\n"
        "def shout(t):\n    return {'r': t.upper()}\n", encoding="utf-8")
    import os
    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        a = Agent(config=Config(data_dir=str(tmp_path / "data"), api_key=None))
        assert "myplug" in a.plugins
        assert a.tools.call("shout", {"t": "hi"})["r"] == "HI"
        a.close()
    finally:
        os.chdir(cwd)


# ── Web /api/traces ──
def test_web_traces_endpoint(agent):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(agent))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        agent.chat("ghi nhớ: x", session="s")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/traces", timeout=5) as r:
            traces = json.loads(r.read().decode())
        assert isinstance(traces, list) and traces
    finally:
        srv.shutdown()
