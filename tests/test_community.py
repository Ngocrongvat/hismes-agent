"""Tests cho community tool pack + skills pack mở rộng."""

import tempfile

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.tools.registry import ToolRegistry
from hismes.tools.community import register_community


@pytest.fixture
def reg():
    r = ToolRegistry()
    register_community(r, workdir=tempfile.mkdtemp())
    return r


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


def test_community_count(reg):
    assert len(reg) >= 30


# ── Data ──
def test_sqlite_query(reg):
    out = reg.call("sqlite_query", {
        "sql": "SELECT name, n FROM t ORDER BY n DESC",
        "data": "CREATE TABLE t(name TEXT, n INT); INSERT INTO t VALUES('a',1),('b',3);"})
    assert out["rows"][0] == {"name": "b", "n": 3}


def test_json_path(reg):
    assert reg.call("json_path", {"text": '{"a":{"b":[10,20]}}', "path": "a.b[1]"})["value"] == 20


def test_flatten_json(reg):
    out = reg.call("flatten_json", {"text": '{"a":{"b":1},"c":[2,3]}'})
    assert out["flat"]["a.b"] == 1 and out["flat"]["c.1"] == 3


# ── Text analytics ──
def test_text_diff_and_similarity(reg):
    assert "diff" in reg.call("text_diff", {"a": "x\ny", "b": "x\nz"})
    assert reg.call("text_similarity", {"a": "hello", "b": "hello"})["ratio"] == 1.0


def test_summarize_extractive(reg):
    text = ("Python phổ biến. Python dễ học. Mèo là động vật. "
            "Python mạnh cho AI. Trời mưa.")
    out = reg.call("summarize_extractive", {"text": text, "sentences": 2})
    assert "Python" in out["summary"]


def test_detect_language(reg):
    assert reg.call("detect_language", {"text": "Xin chào Việt Nam"})["language"] == "vi"
    assert reg.call("detect_language", {"text": "hello world"})["language"] == "en"


def test_sentiment(reg):
    assert reg.call("sentiment", {"text": "tuyệt vời, rất thích"})["sentiment"] == "positive"
    assert reg.call("sentiment", {"text": "thật tệ và xấu"})["sentiment"] == "negative"


def test_word_frequency(reg):
    out = reg.call("word_frequency", {"text": "a a a b b c", "top": 2})
    assert out["top"][0] == ("a", 3)


def test_unique_and_sort_lines(reg):
    assert reg.call("unique_lines", {"text": "a\na\nb"})["removed"] == 1
    assert reg.call("sort_lines", {"text": "c\na\nb"})["result"] == "a\nb\nc"


# ── Web parse ──
def test_parse_url(reg):
    out = reg.call("parse_url", {"url": "https://x.com:8080/p?q=1&r=2#f"})
    assert out["host"] == "x.com" and out["port"] == 8080 and out["query"]["q"] == "1"


def test_parse_rss(reg):
    xml = "<rss><channel><item><title>T1</title><link>u1</link></item></channel></rss>"
    out = reg.call("parse_rss", {"xml_text": xml})
    assert out["items"][0]["title"] == "T1"


def test_extract_links(reg):
    out = reg.call("extract_links", {"html": '<a href="/x">x</a><a href="http://y">y</a>'})
    assert "/x" in out["links"] and "http://y" in out["links"]


# ── Encoding ──
def test_jwt_decode(reg):
    # header {"alg":"HS256"} . payload {"sub":"123"} . sig
    token = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.sig"
    out = reg.call("jwt_decode", {"token": token})
    assert out["payload"]["sub"] == "123"


def test_hmac_sha256(reg):
    import hmac as _h, hashlib
    exp = _h.new(b"key", b"msg", hashlib.sha256).hexdigest()
    assert reg.call("hmac_sha256", {"message": "msg", "key": "key"})["hmac"] == exp


# ── Math ──
def test_correlation_perfect(reg):
    assert reg.call("correlation", {"x": [1, 2, 3], "y": [2, 4, 6]})["correlation"] == 1.0


def test_linear_regression(reg):
    out = reg.call("linear_regression", {"x": [1, 2, 3], "y": [3, 5, 7]})
    assert out["slope"] == 2.0 and out["intercept"] == 1.0


def test_fibonacci(reg):
    assert reg.call("fibonacci", {"n": 7})["sequence"] == [0, 1, 1, 2, 3, 5, 8]


def test_roman_and_morse(reg):
    assert reg.call("int_to_roman", {"n": 2024})["roman"] == "MMXXIV"
    assert reg.call("morse_encode", {"text": "SOS"})["morse"] == "... --- ..."


# ── Code ──
def test_py_syntax_check(reg):
    assert reg.call("py_syntax_check", {"code": "x = 1"})["valid"] is True
    assert reg.call("py_syntax_check", {"code": "def ("})["valid"] is False


# ── Integration: agent has them all ──
def test_agent_tool_count_grew(agent):
    assert len(agent.tools) >= 100


def test_skills_pack_extended(agent):
    names = {s.name for s in agent.skills.all()}
    assert {"code-review", "refactor", "data-analysis", "triage-incident"} <= names
    assert len(names) >= 10
