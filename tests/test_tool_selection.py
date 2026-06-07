"""Tests: smart tool selection, search_capabilities, trace rotation."""

import tempfile

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.agent.tool_select import select_tool_schemas, CORE_TOOLS
from hismes.tools.registry import ToolRegistry, Tool
from hismes.obs.tracer import Tracer


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


# ── Registry search/select ──
def test_registry_search_ranks_by_overlap():
    reg = ToolRegistry()
    reg.add(Tool("encode_b64", "Mã hóa base64 chuỗi", {"type": "object", "properties": {}}, lambda: 1))
    reg.add(Tool("send_email", "Gửi email", {"type": "object", "properties": {}}, lambda: 1))
    hits = reg.search("mã hóa base64")
    assert hits and hits[0]["name"] == "encode_b64"


def test_registry_select_includes_always():
    reg = ToolRegistry()
    for i in range(30):
        reg.add(Tool(f"t{i}", f"tool {i} làm việc {i}", {"type": "object", "properties": {}}, lambda: 1))
    reg.add(Tool("keep_me", "luôn giữ", {"type": "object", "properties": {}}, lambda: 1))
    sel = reg.select("việc 5", limit=10, always={"keep_me"})
    assert "keep_me" in sel
    assert len(sel) <= 10


# ── Agent selection ──
def test_selection_reduces_tool_count(agent):
    sch = select_tool_schemas(agent, "mã hóa base64 chuỗi này")
    names = [s["function"]["name"] for s in sch]
    assert len(names) <= agent.config.max_tools_per_call
    assert len(names) < len(agent.tools)        # đã thu gọn
    assert "base64_encode" in names              # tool liên quan được chọn
    assert CORE_TOOLS & set(names)               # có CORE


def test_selection_disabled_when_cap_zero(agent):
    agent.config.max_tools_per_call = 0
    sch = select_tool_schemas(agent, "bất kỳ")
    assert len(sch) == len(agent.tools)


def test_search_capabilities_tool(agent):
    out = agent.tools.call("search_capabilities", {"query": "giai thừa"})
    assert any(c["name"] == "factorial" for c in out["capabilities"])


def test_core_tools_present(agent):
    for name in ("remember", "recall", "now", "search_capabilities"):
        assert agent.tools.get(name) is not None


def test_chat_still_works_with_selection(agent):
    # echo vẫn kích hoạt remember (CORE) dù tool set thu gọn
    kinds = []
    agent.chat("hãy ghi nhớ: tôi thích trà", session="s",
               on_event=lambda e: kinds.append(e.kind))
    assert agent.store.recall("trà")


# ── Trace rotation ──
def test_trace_rotation(tmp_path):
    path = str(tmp_path / "tr.jsonl")
    t = Tracer(store_path=path, max_lines=100)
    for i in range(450):   # vượt max_lines, rotate kích hoạt mỗi 200 writes
        with t.span(f"op{i}", kind="tool"):
            pass
    lines = (tmp_path / "tr.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 100   # đã xoay vòng, không phình
