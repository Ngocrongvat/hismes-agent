"""Tests cho convert, validate, colorgeo packs."""

import tempfile

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.tools.registry import ToolRegistry
from hismes.tools.convert import register_convert
from hismes.tools.validate import register_validate
from hismes.tools.colorgeo import register_colorgeo


@pytest.fixture
def cv():
    r = ToolRegistry(); register_convert(r); return r


@pytest.fixture
def vd():
    r = ToolRegistry(); register_validate(r); return r


@pytest.fixture
def cg():
    r = ToolRegistry(); register_colorgeo(r); return r


# ── Convert ──
def test_parse_ini(cv):
    out = cv.call("parse_ini", {"text": "[db]\nhost = localhost\nport = 5432"})
    assert out["data"]["db"]["host"] == "localhost"


def test_parse_toml(cv):
    out = cv.call("parse_toml", {"text": 'name = "hismes"\n[dep]\nx = 1'})
    assert out["data"]["name"] == "hismes" and out["data"]["dep"]["x"] == 1


def test_csv_tsv_and_json_csv(cv):
    assert cv.call("csv_to_tsv", {"text": "a,b\n1,2"})["tsv"] == "a\tb\n1\t2"
    out = cv.call("json_to_csv", {"text": '[{"a":1,"b":2}]'})
    assert "a,b" in out["csv"] and "1,2" in out["csv"]


def test_mimetype(cv):
    assert cv.call("mimetype", {"filename": "a.json"})["mimetype"] == "application/json"


def test_binary_roundtrip(cv):
    b = cv.call("text_to_binary", {"text": "Hi"})["binary"]
    assert cv.call("binary_to_text", {"binary": b})["result"] == "Hi"


def test_base58_nato_gray(cv):
    assert cv.call("base58_encode", {"text": "hi"})["result"] == "8wr"
    assert cv.call("nato_phonetic", {"text": "AB"})["nato"] == "Alfa Bravo"
    assert cv.call("gray_code", {"n": 4})["gray"] == 6


def test_checksums(cv):
    import zlib
    assert cv.call("crc32", {"text": "abc"})["crc32"] == format(zlib.crc32(b"abc"), "08x")


def test_number_to_words(cv):
    assert cv.call("number_to_words", {"n": 21})["words"] == "hai mươi một"
    assert cv.call("number_to_words", {"n": 0})["words"] == "không"


# ── Validate ──
def test_email_url_ip(vd):
    assert vd.call("validate_email", {"email": "a@b.com"})["valid"]
    assert not vd.call("validate_email", {"email": "bad"})["valid"]
    assert vd.call("validate_url", {"url": "https://x.com/y"})["valid"]
    assert vd.call("validate_ip", {"ip": "10.0.0.1"})["valid"]


def test_luhn(vd):
    assert vd.call("luhn_check", {"number": "4539578763621486"})["valid"]
    assert not vd.call("luhn_check", {"number": "1234567890123456"})["valid"]


def test_isbn(vd):
    assert vd.call("isbn_check", {"isbn": "0-306-40615-2"})["valid"]
    assert vd.call("isbn_check", {"isbn": "978-0-306-40615-7"})["valid"]


def test_palindrome_anagram(vd):
    assert vd.call("is_palindrome", {"text": "A man a plan a canal Panama"})["palindrome"]
    assert vd.call("is_anagram", {"a": "listen", "b": "silent"})["anagram"]


def test_password_strength(vd):
    weak = vd.call("password_strength", {"password": "abc"})
    strong = vd.call("password_strength", {"password": "Abcd1234!xyz"})
    assert weak["level"] == "yếu" and strong["level"] == "mạnh"


def test_regex_and_json_valid(vd):
    assert vd.call("regex_test", {"pattern": r"\d+", "text": "abc123"})["matched"] == "123"
    assert vd.call("json_valid", {"text": '{"a":1}'})["valid"]
    assert not vd.call("json_valid", {"text": "{bad}"})["valid"]


def test_uuid5_deterministic(vd):
    a = vd.call("uuid5", {"name": "example.com"})["uuid"]
    b = vd.call("uuid5", {"name": "example.com"})["uuid"]
    assert a == b


def test_dice_notation(vd):
    out = vd.call("dice_notation", {"notation": "2d6+3"})
    assert len(out["rolls"]) == 2 and out["modifier"] == 3
    assert 5 <= out["total"] <= 15


def test_generators_shape(vd):
    assert vd.call("lorem_ipsum", {"words": 5})["text"]
    p = vd.call("fake_person", {})
    assert "@" in p["email"] and p["name"]


# ── ColorGeo ──
def test_color_conversions(cg):
    assert cg.call("hex_to_rgb", {"hex_color": "#ff0000"}) == {"r": 255, "g": 0, "b": 0}
    assert cg.call("rgb_to_hex", {"r": 255, "g": 0, "b": 0})["hex"] == "#ff0000"
    hsl = cg.call("rgb_to_hsl", {"r": 255, "g": 0, "b": 0})
    assert hsl["h"] == 0.0 and hsl["l"] == 50.0


def test_contrast(cg):
    out = cg.call("color_contrast", {"hex1": "#000000", "hex2": "#ffffff"})
    assert out["ratio"] == 21.0 and out["wcag_aaa"]


def test_geo(cg):
    km = cg.call("haversine", {"lat1": 21.0, "lon1": 105.8,
                               "lat2": 10.8, "lon2": 106.6})["km"]
    assert 1100 < km < 1200
    assert "°" in cg.call("dd_to_dms", {"decimal": 21.5})["dms"]


def test_datetime_advanced(cg):
    assert cg.call("is_leap_year", {"year": 2024})["leap"]
    assert cg.call("days_in_month", {"year": 2024, "month": 2})["days"] == 29
    assert cg.call("business_days", {"start": "2026-06-08", "end": "2026-06-12"})["business_days"] == 5
    assert cg.call("quarter_of", {"date": "2026-06-08"})["quarter"] == 2
    assert cg.call("zodiac_sign", {"month": 8, "day": 15})["zodiac"] == "Sư Tử"


# ── Integration ──
def test_agent_tool_total():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    try:
        assert len(a.tools) >= 215
        assert len(a.skills.all()) >= 15
    finally:
        a.close()
