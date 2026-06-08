"""Tests cho finance/crypto, NLP nâng cao, automation/scheduling packs."""

import tempfile

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.tools.registry import ToolRegistry
from hismes.tools.finance import register_finance
from hismes.tools.nlp import register_nlp
from hismes.tools.automation import register_automation, cron_next


@pytest.fixture
def fin():
    r = ToolRegistry(); register_finance(r); return r


@pytest.fixture
def nlp():
    r = ToolRegistry(); register_nlp(r); return r


@pytest.fixture
def auto():
    r = ToolRegistry(); register_automation(r); return r


# ── Finance ──
def test_compound_interest(fin):
    out = fin.call("compound_interest", {"principal": 1000, "rate": 0.1, "periods": 2})
    assert out["amount"] == 1210.0


def test_loan_payment(fin):
    out = fin.call("loan_payment", {"principal": 100000, "annual_rate": 0.12, "months": 12})
    assert 8800 < out["monthly_payment"] < 8900
    assert out["total_interest"] > 0


def test_roi_and_cagr(fin):
    assert fin.call("roi", {"gain": 150, "cost": 100})["roi_percent"] == 50.0
    assert fin.call("cagr", {"begin": 100, "end": 200, "years": 3})["cagr_percent"] == 25.99


def test_npv(fin):
    out = fin.call("npv", {"rate": 0.1, "cashflows": [-100, 60, 60]})
    assert round(out["npv"]) == 4   # ~4.13


def test_tip_discount_tax(fin):
    assert fin.call("tip", {"amount": 100, "percent": 10})["total"] == 110.0
    assert fin.call("discount", {"price": 200, "percent": 25})["final"] == 150.0
    assert fin.call("tax", {"amount": 100, "rate": 8})["total"] == 108.0


# ── Cipher ──
def test_caesar_roundtrip(fin):
    enc = fin.call("caesar_cipher", {"text": "Hello", "shift": 3})["result"]
    dec = fin.call("caesar_cipher", {"text": enc, "shift": -3})["result"]
    assert dec == "Hello"


def test_vigenere_roundtrip(fin):
    enc = fin.call("vigenere_cipher", {"text": "ATTACK", "key": "LEMON"})["result"]
    dec = fin.call("vigenere_cipher", {"text": enc, "key": "LEMON", "decrypt": True})["result"]
    assert dec == "ATTACK"


def test_atbash_and_base32(fin):
    assert fin.call("atbash_cipher", {"text": "abc"})["result"] == "zyx"
    enc = fin.call("base32_encode", {"text": "hi"})["result"]
    assert fin.call("base32_decode", {"text": enc})["result"] == "hi"


# ── NLP ──
def test_ngrams(nlp):
    assert nlp.call("ngrams", {"text": "a b c", "n": 2})["ngrams"] == ["a b", "b c"]


def test_keywords_removes_stopwords(nlp):
    out = nlp.call("keywords", {"text": "the quick brown fox the the quick", "top": 2})
    assert "the" not in out["keywords"] and "quick" in out["keywords"]


def test_levenshtein_and_jaccard(nlp):
    assert nlp.call("levenshtein", {"a": "kitten", "b": "sitting"})["distance"] == 3
    assert nlp.call("jaccard_similarity", {"a": "a b c", "b": "a b d"})["similarity"] == 0.5


def test_cosine_text_identical(nlp):
    assert nlp.call("cosine_similarity_text", {"a": "x y z", "b": "x y z"})["cosine"] == 1.0


def test_readability_levels(nlp):
    out = nlp.call("readability", {"text": "The cat sat. The dog ran."})
    assert out["level"] in ("dễ", "trung bình", "khó")


def test_extract_entities(nlp):
    out = nlp.call("extract_entities", {"text": "Gặp John lúc 2024-06-08, số 42 #urgent"})
    assert "42" in out["numbers"] and any("2024" in d for d in out["dates"])
    assert "#urgent" in out["hashtags"]


def test_spell_suggest(nlp):
    out = nlp.call("spell_suggest", {"word": "pythoon", "vocabulary": ["python", "java", "ruby"]})
    assert "python" in out["suggestions"]


def test_remove_stopwords_vi(nlp):
    out = nlp.call("remove_stopwords", {"text": "tôi và bạn là người"})
    assert "và" not in out["result"] and "người" in out["result"]


# ── Automation ──
def test_cron_next_daily():
    out = cron_next("0 9 * * *", after_iso="2026-06-08T08:00")
    assert out["next"] == "2026-06-08T09:00"


def test_cron_next_every_5min(auto):
    out = auto.call("cron_next", {"expr": "*/5 * * * *", "after_iso": "2026-06-08T10:02"})
    assert out["next"] == "2026-06-08T10:05"


def test_parse_duration(auto):
    assert auto.call("parse_duration", {"text": "1h30m"})["seconds"] == 5400


def test_humanize_seconds(auto):
    assert "giờ" in auto.call("humanize_seconds", {"seconds": 3700})["human"]


def test_render_template(auto):
    out = auto.call("render_template", {"template": "Hi {{name}}!", "variables": {"name": "Bob"}})
    assert out["result"] == "Hi Bob!"


def test_run_pipeline(auto):
    register_finance(auto)   # thêm tool tài chính vào cùng registry để pipeline gọi
    out = auto.call("run_pipeline", {"steps": [
        {"tool": "tip", "args": {"amount": 100, "percent": 10}},
        {"tool": "discount", "args": {"price": 200, "percent": 50}},
    ]})
    assert out["steps"] == 2
    assert out["results"][0]["result"]["total"] == 110.0


def test_next_weekday(auto):
    out = auto.call("next_weekday", {"weekday": "mon", "after_iso": "2026-06-08"})  # 8/6 là T2
    assert out["date"] == "2026-06-15"


# ── Integration ──
def test_agent_total_tools():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    try:
        assert len(a.tools) >= 140
    finally:
        a.close()
