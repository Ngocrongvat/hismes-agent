"""Converters & encoding extras — INI/TOML/CSV/TSV, mimetypes, base58, binary,
NATO phonetic, gray code, CRC32/Adler32, number→words. Stdlib, offline.
"""

from __future__ import annotations

import configparser
import csv as _csv
import io
import json as _json
import mimetypes
import zlib
from .registry import Tool

try:
    import tomllib
except ImportError:  # py<3.11
    tomllib = None

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_NATO = {"a": "Alfa", "b": "Bravo", "c": "Charlie", "d": "Delta", "e": "Echo",
         "f": "Foxtrot", "g": "Golf", "h": "Hotel", "i": "India", "j": "Juliett",
         "k": "Kilo", "l": "Lima", "m": "Mike", "n": "November", "o": "Oscar",
         "p": "Papa", "q": "Quebec", "r": "Romeo", "s": "Sierra", "t": "Tango",
         "u": "Uniform", "v": "Victor", "w": "Whiskey", "x": "Xray", "y": "Yankee",
         "z": "Zulu", "0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four",
         "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine"}

_ONES = ["", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _num_words_vi(n: int) -> str:
    if n == 0:
        return "không"
    if n < 0:
        return "âm " + _num_words_vi(-n)
    parts = []
    units = [(1_000_000_000, "tỷ"), (1_000_000, "triệu"), (1_000, "nghìn"), (1, "")]
    for value, name in units:
        if n >= value:
            q = n // value
            n %= value
            parts.append(f"{_three_digits(q)} {name}".strip())
    return " ".join(parts).strip()


def _three_digits(n: int) -> str:
    out = []
    h, t, u = n // 100, (n % 100) // 10, n % 10
    if h:
        out.append(f"{_ONES[h]} trăm")
    if t > 1:
        out.append(f"{_ONES[t]} mươi")
    elif t == 1:
        out.append("mười")
    if u:
        out.append(_ONES[u])
    return " ".join(out)


def register_convert(registry) -> None:
    add = registry.add
    S = {"type": "string"}

    def T(name, desc, props, fn, required=None):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)}, fn))

    # ── Config formats ──
    def parse_ini(text):
        cp = configparser.ConfigParser()
        try:
            cp.read_string(text)
        except configparser.Error as e:
            return {"error": str(e)}
        return {"data": {s: dict(cp.items(s)) for s in cp.sections()}}
    T("parse_ini", "Phân tích file INI thành dict.", {"text": S}, parse_ini)

    def parse_toml(text):
        if tomllib is None:
            return {"error": "tomllib cần Python 3.11+"}
        try:
            return {"data": tomllib.loads(text)}
        except Exception as e:
            return {"error": str(e)}
    T("parse_toml", "Phân tích TOML thành dict.", {"text": S}, parse_toml)

    def csv_to_tsv(text):
        rows = list(_csv.reader(io.StringIO(text)))
        return {"tsv": "\n".join("\t".join(r) for r in rows)}
    T("csv_to_tsv", "Đổi CSV → TSV.", {"text": S}, csv_to_tsv)

    def json_to_csv(text):
        data = _json.loads(text)
        if not isinstance(data, list) or not data:
            return {"error": "cần mảng object JSON"}
        keys = list(data[0].keys())
        buf = io.StringIO()
        w = _csv.DictWriter(buf, fieldnames=keys)
        w.writeheader()
        for row in data:
            w.writerow(row)
        return {"csv": buf.getvalue().strip()}
    T("json_to_csv", "Đổi mảng JSON → CSV.", {"text": S}, json_to_csv)

    # ── MIME ──
    def mimetype(filename):
        mt, enc = mimetypes.guess_type(filename)
        return {"mimetype": mt or "application/octet-stream", "encoding": enc}
    T("mimetype", "Đoán MIME type theo tên/đuôi file.", {"filename": S}, mimetype)

    # ── Base58 ──
    def base58_encode(text):
        n = int.from_bytes(text.encode(), "big")
        out = ""
        while n:
            n, r = divmod(n, 58)
            out = _B58[r] + out
        pad = len(text) - len(text.lstrip("\x00"))
        return {"result": "1" * pad + out}
    T("base58_encode", "Mã hóa base58 (kiểu Bitcoin).", {"text": S}, base58_encode)

    # ── Binary text ──
    def text_to_binary(text):
        return {"binary": " ".join(format(b, "08b") for b in text.encode())}
    T("text_to_binary", "Chuỗi → nhị phân 8 bit.", {"text": S}, text_to_binary)

    def binary_to_text(binary):
        try:
            bits = binary.split()
            return {"result": bytes(int(b, 2) for b in bits).decode(errors="replace")}
        except ValueError as e:
            return {"error": str(e)}
    T("binary_to_text", "Nhị phân → chuỗi.", {"binary": S}, binary_to_text)

    # ── NATO / gray ──
    def nato_phonetic(text):
        return {"nato": " ".join(_NATO.get(c, c) for c in text.lower() if c.strip())}
    T("nato_phonetic", "Đánh vần NATO (Alfa Bravo...).", {"text": S}, nato_phonetic)

    def gray_code(n):
        n = int(n)
        return {"gray": n ^ (n >> 1), "binary": format(n ^ (n >> 1), "b")}
    T("gray_code", "Mã Gray của một số nguyên.", {"n": {"type": "integer"}}, gray_code)

    # ── Checksums ──
    T("crc32", "CRC32 của chuỗi.", {"text": S},
      lambda text: {"crc32": format(zlib.crc32(text.encode()) & 0xffffffff, "08x")})
    T("adler32", "Adler-32 của chuỗi.", {"text": S},
      lambda text: {"adler32": format(zlib.adler32(text.encode()) & 0xffffffff, "08x")})

    # ── Number → words (tiếng Việt) ──
    T("number_to_words", "Đọc số thành chữ (tiếng Việt).", {"n": {"type": "integer"}},
      lambda n: {"words": _num_words_vi(int(n))})
