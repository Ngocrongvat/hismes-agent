"""Tests: retry/rate-limit, persistent traces, streaming planner, collab, graph viz."""

import json
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.providers.retry import RetryProvider, _is_transient
from hismes.providers.base import ChatResult
from hismes.providers.echo import EchoProvider
from hismes.agent.collab import AgentTeam, Role
from hismes.web.server import make_handler, _graph_data


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


# ── 1. Retry / rate-limit ──
class FlakyProvider(EchoProvider):
    def __init__(self, fail_times):
        self.fail_times = fail_times
        self.calls = 0

    def chat(self, messages, tools=None, model=None, temperature=0.7):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError("LLM HTTP 429: rate limit")
        return ChatResult(text="ok")


def test_is_transient():
    assert _is_transient(RuntimeError("HTTP 429"))
    assert _is_transient(RuntimeError("503 service"))
    assert not _is_transient(RuntimeError("HTTP 400 bad request"))


def test_retry_recovers_after_429():
    inner = FlakyProvider(fail_times=2)
    rp = RetryProvider(inner, max_retries=3, base_delay=0, sleep=lambda s: None)
    res = rp.chat([{"role": "user", "content": "hi"}])
    assert res.text == "ok" and inner.calls == 3


def test_retry_gives_up_on_permanent():
    class Bad(EchoProvider):
        def chat(self, *a, **k):
            raise RuntimeError("HTTP 400 bad request")
    rp = RetryProvider(Bad(), max_retries=2, base_delay=0, sleep=lambda s: None)
    with pytest.raises(RuntimeError):
        rp.chat([{"role": "user", "content": "hi"}])


def test_rate_limit_throttles():
    slept = []
    rp = RetryProvider(EchoProvider(), min_interval=0.1, sleep=lambda s: slept.append(s))
    rp.chat([{"role": "user", "content": "a"}])
    rp.chat([{"role": "user", "content": "b"}])
    assert any(s > 0 for s in slept)   # lần 2 bị giãn nhịp


# ── 2. Persistent traces ──
def test_traces_persisted_to_disk(agent):
    agent.chat("ghi nhớ: x", session="s")
    persisted = agent.tracer.load_persisted()
    assert persisted and any(p["kind"] in ("llm", "tool") for p in persisted)


def test_traces_survive_restart(agent):
    agent.chat("tính toán giúp", session="s")
    a2 = Agent(config=Config(data_dir=agent.config.data_dir, api_key=None))
    try:
        assert a2.tracer.load_persisted()   # đọc lại từ traces.jsonl
    finally:
        a2.close()


# ── 3. Streaming planner ──
def test_plan_stream_events(agent):
    events = list(agent.planner.execute_stream("việc A và việc B"))
    kinds = [e["event"] for e in events]
    assert kinds[0] == "plan"
    assert kinds[-1] == "done"
    assert kinds.count("step_start") == 2
    assert kinds.count("step_output") == 2


# ── 4. Multi-agent collaboration ──
def test_collab_default_roles(agent):
    contribs = AgentTeam(agent).collaborate("nên dùng SQL hay NoSQL?")
    roles = [c.role for c in contribs]
    assert roles == ["Researcher", "Critic", "Synthesizer"]


def test_collab_rounds(agent):
    team = AgentTeam(agent, roles=[Role("A", "vai A"), Role("B", "vai B")])
    contribs = team.collaborate("task", rounds=2)
    assert len(contribs) == 4   # 2 role × 2 vòng


def test_collab_tool_registered(agent):
    out = agent.tools.call("collaborate", {"task": "x"})
    assert len(out["contributions"]) == 3


# ── 5. Graph visualization data ──
def test_graph_data_nodes_edges(agent):
    a = agent.store.remember("Hà Nội thủ đô")
    b = agent.store.remember("Việt Nam quốc gia")
    agent.store.link(a, b, weight=0.9)
    g = _graph_data(agent)
    ids = {n["id"] for n in g["nodes"]}
    assert a in ids and b in ids
    assert any({e["src"], e["dst"]} == {a, b} for e in g["edges"])


def test_web_graph_and_plan_endpoints(agent):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(agent))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/graph", timeout=5) as r:
            g = json.loads(r.read().decode())
        assert "nodes" in g and "edges" in g
        url = f"http://127.0.0.1:{port}/api/plan/stream?goal=" + urllib.parse.quote("x và y")
        with urllib.request.urlopen(url, timeout=5) as r:
            raw = r.read().decode()
        assert "event: plan" in raw and "event: done" in raw
    finally:
        srv.shutdown()
