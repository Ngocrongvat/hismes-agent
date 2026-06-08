"""Tests: MCP server, Gemini adapter, web_search DDG backend, compression keep-first."""

import json
import tempfile

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.mcp.server import handle_request
from hismes.providers.gemini import GeminiProvider
from hismes.providers.base import ChatResult
from hismes.tools.registry import ToolRegistry
from hismes.tools.capabilities import register_capabilities
from hismes.memory.compress import ContextCompressor


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


# ── MCP server ──
def test_mcp_initialize(agent):
    r = handle_request(agent, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert r["result"]["serverInfo"]["name"] == "hismes-agent"
    assert "protocolVersion" in r["result"]


def test_mcp_notification_returns_none(agent):
    assert handle_request(agent, {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_mcp_tools_list(agent):
    r = handle_request(agent, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = r["result"]["tools"]
    assert len(tools) >= 200
    assert all("name" in t and "inputSchema" in t for t in tools)


def test_mcp_tools_call(agent):
    r = handle_request(agent, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                               "params": {"name": "calculate", "arguments": {"expression": "6*7"}}})
    assert not r["result"]["isError"]
    assert json.loads(r["result"]["content"][0]["text"])["result"] == 42


def test_mcp_unknown_tool_error(agent):
    r = handle_request(agent, {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                               "params": {"name": "nope", "arguments": {}}})
    assert "error" in r


def test_mcp_method_not_found(agent):
    r = handle_request(agent, {"jsonrpc": "2.0", "id": 5, "method": "bogus"})
    assert r["error"]["code"] == -32601


# ── Gemini adapter ──
def test_gemini_message_conversion():
    p = GeminiProvider(api_key="k")
    system, contents = p._to_contents([
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "hello"},
    ])
    assert system == "sys"
    assert contents[0]["role"] == "user" and contents[0]["parts"][0]["text"] == "hi"
    assert contents[1]["role"] == "model"   # assistant → model


def test_gemini_available():
    assert GeminiProvider(api_key="k").available
    assert not GeminiProvider(api_key="").available


def test_gemini_via_factory():
    from hismes.providers.factory import build_provider
    p = build_provider(Config(data_dir=tempfile.mkdtemp(), provider="gemini", api_key="k"))
    assert "gemini" in p.name   # bọc RetryProvider


# ── web_search DuckDuckGo (mock mạng) ──
def test_web_search_duckduckgo(monkeypatch):
    reg = ToolRegistry()
    register_capabilities(reg)
    import hismes.tools.capabilities as cap

    html_resp = ('<a class="result__a" href="https://duckduckgo.com/l/?uddg='
                 'https%3A%2F%2Fexample.com%2Fpage">Example Title</a>')

    class R:
        def read(self): return html_resp.encode()
        def __enter__(self): return self
        def __exit__(self, *a): pass

    monkeypatch.delenv("HISMES_SEARCH_URL", raising=False)
    monkeypatch.setattr(cap.urllib.request, "urlopen", lambda *a, **k: R())
    out = reg.call("web_search", {"query": "test", "limit": 3})
    assert out["backend"] == "duckduckgo"
    assert out["results"][0]["url"] == "https://example.com/page"
    assert "Example Title" in out["results"][0]["title"]


# ── Context compression keep-first ──
def test_compress_keeps_first_and_recent():
    h = [{"role": "user", "content": f"m{i}"} for i in range(30)]
    out = ContextCompressor(threshold=20, keep_recent=4, keep_first=2).maybe_compress(h)
    assert out[0]["content"] == "m0"            # giữ lượt đầu (task)
    assert out[1]["content"] == "m1"
    assert out[2]["role"] == "system" and "Tóm tắt" in out[2]["content"]
    assert out[-1]["content"] == "m29"          # giữ lượt gần nhất
    assert len(out) == 7


def test_compress_short_untouched():
    h = [{"role": "user", "content": str(i)} for i in range(10)]
    assert ContextCompressor(threshold=20).maybe_compress(h) == h
