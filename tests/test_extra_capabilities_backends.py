"""Tests: extra tools, capability registries, exec backends, compression,
secrets, anthropic adapter, model metadata, skills pack."""

import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.tools.registry import ToolRegistry
from hismes.tools.extra import register_extra
from hismes.tools.capabilities import register_capabilities, _strip_html
from hismes.exec_.backends import LocalBackend, SSHBackend, ModalBackend, get_backend
from hismes.memory.compress import ContextCompressor, heuristic_summary
from hismes.secrets import SecretResolver
from hismes.providers.models import all_models, find_models, KNOWN_MODELS
from hismes.providers.anthropic import AnthropicProvider


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


# ── Extra tools ──
def test_extra_tools_count():
    reg = ToolRegistry()
    register_extra(reg)
    assert len(reg) >= 40   # nhiều tool mới


def test_extra_tool_results():
    reg = ToolRegistry()
    register_extra(reg)
    assert reg.call("upper", {"text": "abc"})["result"] == "ABC"
    assert reg.call("slugify", {"text": "Xin Chào"})["slug"] == "xin-chao"
    assert reg.call("base64_encode", {"text": "hi"})["result"] == "aGk="
    assert reg.call("hash_md5", {"text": "abc"})["md5"] == "900150983cd24fb0d6963f7d28e17f72"
    assert reg.call("gcd", {"a": 12, "b": 18})["gcd"] == 6
    assert reg.call("is_prime", {"n": 7})["prime"] is True
    assert reg.call("base_convert", {"value": "255", "from_base": 10, "to_base": 16})["result"] == "ff"


def test_strip_accents_and_reverse():
    reg = ToolRegistry()
    register_extra(reg)
    assert reg.call("strip_accents", {"text": "Việt"})["result"] == "Viet"
    assert reg.call("reverse", {"text": "abc"})["result"] == "cba"


# ── Capabilities ──
def test_capability_tools_registered():
    reg = ToolRegistry()
    register_capabilities(reg)
    for name in ("browser_fetch", "web_search", "image_gen", "tts", "transcribe"):
        assert reg.get(name) is not None


def test_strip_html():
    assert _strip_html("<p>Hello <b>world</b></p><script>x()</script>") == "Hello world"


def test_browser_fetch_real():
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            body = b"<html><head><title>Test Page</title></head><body><p>Noi dung</p></body></html>"
            self.send_response(200); self.send_header("Content-Type", "text/html")
            self.end_headers(); self.wfile.write(body)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        reg = ToolRegistry(); register_capabilities(reg)
        out = reg.call("browser_fetch", {"url": f"http://127.0.0.1:{port}/"})
        assert out["title"] == "Test Page" and "Noi dung" in out["text"]
    finally:
        srv.shutdown()


def test_web_search_default_duckduckgo(monkeypatch):
    reg = ToolRegistry(); register_capabilities(reg)
    import hismes.tools.capabilities as cap
    monkeypatch.delenv("HISMES_SEARCH_URL", raising=False)
    # chặn mạng: trả HTML rỗng → backend duckduckgo, results rỗng (không crash)
    class R:
        def read(self): return b""
        def __enter__(self): return self
        def __exit__(self, *a): pass
    monkeypatch.setattr(cap.urllib.request, "urlopen", lambda *a, **k: R())
    out = reg.call("web_search", {"query": "x"})
    assert out["backend"] == "duckduckgo" and out["results"] == []


# ── Exec backends ──
def test_local_backend_runs():
    res = LocalBackend().run("echo hello")
    assert res.code == 0 and "hello" in res.stdout and res.backend == "local"


def test_ssh_backend_builds_command():
    cmd = SSHBackend(host="h", user="u", port=2222, key="/k")._ssh_cmd("ls")
    assert "u@h" in cmd and "2222" in cmd and "/k" in cmd and cmd[-1] == "ls"


def test_modal_backend_needs_sdk():
    res = ModalBackend().run("echo x")
    assert res.code == 127 and "modal" in res.stderr


def test_get_backend_default_local():
    assert get_backend("unknown").name == "local"


def test_run_local_tool(agent):
    assert "hi" in agent.tools.call("run_local", {"command": "echo hi"})["stdout"]


# ── Context compression ──
def test_heuristic_summary():
    msgs = [{"role": "user", "content": "xin chào"}, {"role": "assistant", "content": "chào bạn"}]
    s = heuristic_summary(msgs)
    assert "user" in s and "xin chào" in s


def test_compressor_keeps_short_history():
    c = ContextCompressor(threshold=20, keep_recent=6)
    hist = [{"role": "user", "content": str(i)} for i in range(10)]
    assert c.maybe_compress(hist) == hist   # ngắn → giữ nguyên


def test_compressor_compresses_long_history():
    c = ContextCompressor(threshold=20, keep_recent=6, keep_first=2)
    hist = [{"role": "user", "content": str(i)} for i in range(40)]
    out = c.maybe_compress(hist)
    assert out[0]["content"] == "0"            # giữ lượt đầu (task context)
    assert any(m["role"] == "system" and "Tóm tắt" in m["content"] for m in out)
    assert len(out) == 9   # 2 đầu + 1 tóm tắt + 6 gần nhất


def test_compress_tool_registered(agent):
    agent.chat("ghi nhớ: x", session="s")
    out = agent.tools.call("compress_context", {"session": "s"})
    assert "summary" in out


# ── Secrets ──
def test_secret_resolver_env(monkeypatch):
    monkeypatch.setenv("MY_SECRET", "val")
    sr = SecretResolver()
    assert sr.get("MY_SECRET") == "val" and sr.has("MY_SECRET")


def test_secret_resolver_file(tmp_path):
    (tmp_path / "secrets.json").write_text('{"K": "v"}', encoding="utf-8")
    sr = SecretResolver(str(tmp_path))
    assert sr.get("K") == "v" and "K" in sr.keys()


# ── Model metadata ──
def test_model_catalog():
    models = all_models()
    assert len(models) >= 30
    assert any("hermes" in m for m in models)   # có model Nous
    assert "nous" in KNOWN_MODELS


def test_find_models():
    assert all("claude" in m for m in find_models("claude"))


# ── Anthropic adapter ──
def test_anthropic_message_conversion():
    p = AnthropicProvider(api_key="k")
    system, msgs = p._to_anthropic([
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hi"},
        {"role": "tool", "tool_call_id": "t1", "content": "res"},
    ])
    assert system == "sys"
    assert msgs[0] == {"role": "user", "content": "hi"}
    assert msgs[1]["content"][0]["type"] == "tool_result"


def test_anthropic_available():
    assert AnthropicProvider(api_key="k").available
    assert not AnthropicProvider(api_key="").available


# ── Skills pack + total counts ──
def test_skills_pack_loaded(agent):
    names = {s.name for s in agent.skills.all()}
    assert {"debug-error", "research-topic", "write-tests"} <= names


def test_total_tool_count(agent):
    assert len(agent.tools) >= 70   # ngang/vượt Hermes
