"""Bộ tool mở rộng (stdlib) — bổ sung số lượng & độ phủ ngang/vượt Hermes.

Nhóm: text, encoding/hash, data/JSON/CSV, datetime, math, web utils, random/id.
Tất cả thuần stdlib, an toàn, không gọi mạng (trừ nhóm web tách riêng).
"""

from __future__ import annotations

import base64
import binascii
import csv as _csv
import datetime as _dt
import hashlib
import io
import json as _json
import math
import random
import re
import statistics
import textwrap
import unicodedata
import urllib.parse
import uuid as _uuid
from .registry import Tool


def register_extra(registry) -> None:
    add = registry.add

    def T(name, desc, props, fn, required=None, dangerous=False):
        add(Tool(name, desc,
                 {"type": "object", "properties": props, "required": required or list(props)},
                 fn, dangerous=dangerous))

    S = {"type": "string"}
    I = {"type": "integer"}

    # ── Text ──
    T("upper", "Chuyển chuỗi thành chữ HOA.", {"text": S}, lambda text: {"result": text.upper()})
    T("lower", "Chuyển chuỗi thành chữ thường.", {"text": S}, lambda text: {"result": text.lower()})
    T("title_case", "Viết hoa đầu mỗi từ.", {"text": S}, lambda text: {"result": text.title()})
    T("strip_accents", "Bỏ dấu tiếng Việt/Unicode.", {"text": S},
      lambda text: {"result": "".join(c for c in unicodedata.normalize("NFD", text)
                                      if unicodedata.category(c) != "Mn")})
    T("slugify", "Tạo slug URL từ chuỗi.", {"text": S},
      lambda text: {"slug": re.sub(r"[^a-z0-9]+", "-",
                    "".join(c for c in unicodedata.normalize("NFD", text.lower())
                            if unicodedata.category(c) != "Mn")).strip("-")})
    T("reverse", "Đảo ngược chuỗi.", {"text": S}, lambda text: {"result": text[::-1]})
    T("word_count2", "Đếm từ, ký tự, dòng.", {"text": S},
      lambda text: {"words": len(text.split()), "chars": len(text),
                    "lines": len(text.splitlines())})
    T("wrap_text", "Xuống dòng theo độ rộng.", {"text": S, "width": I},
      lambda text, width=80: {"result": textwrap.fill(text, width=width)}, required=["text"])
    T("replace", "Thay thế chuỗi con.", {"text": S, "old": S, "new": S},
      lambda text, old, new: {"result": text.replace(old, new)})
    T("regex_findall", "Tìm tất cả khớp regex.", {"text": S, "pattern": S},
      lambda text, pattern: {"matches": re.findall(pattern, text)})
    T("regex_replace", "Thay thế bằng regex.", {"text": S, "pattern": S, "repl": S},
      lambda text, pattern, repl: {"result": re.sub(pattern, repl, text)})
    T("extract_emails", "Trích email từ văn bản.", {"text": S},
      lambda text: {"emails": re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)})
    T("extract_urls", "Trích URL từ văn bản.", {"text": S},
      lambda text: {"urls": re.findall(r"https?://[^\s)]+", text)})

    # ── Encoding / hash ──
    T("base64_encode", "Mã hóa base64.", {"text": S},
      lambda text: {"result": base64.b64encode(text.encode()).decode()})
    T("base64_decode", "Giải mã base64.", {"text": S},
      lambda text: {"result": base64.b64decode(text).decode(errors="replace")})
    T("url_encode", "Mã hóa URL (percent).", {"text": S},
      lambda text: {"result": urllib.parse.quote(text)})
    T("url_decode", "Giải mã URL.", {"text": S},
      lambda text: {"result": urllib.parse.unquote(text)})
    T("hex_encode", "Chuỗi → hex.", {"text": S},
      lambda text: {"result": text.encode().hex()})
    T("hex_decode", "Hex → chuỗi.", {"text": S},
      lambda text: {"result": binascii.unhexlify(text).decode(errors="replace")})
    for algo in ("md5", "sha1", "sha256", "sha512"):
        T(f"hash_{algo}", f"Băm {algo}.", {"text": S},
          (lambda a: lambda text: {a: hashlib.new(a, text.encode()).hexdigest()})(algo))
    T("rot13", "Mã hóa ROT13.", {"text": S},
      lambda text: {"result": __import__("codecs").encode(text, "rot13")})

    # ── Data / JSON / CSV ──
    T("json_format", "Định dạng JSON đẹp.", {"text": S},
      lambda text: {"result": _json.dumps(_json.loads(text), indent=2, ensure_ascii=False)})
    T("json_minify", "Nén JSON.", {"text": S},
      lambda text: {"result": _json.dumps(_json.loads(text), separators=(",", ":"),
                                          ensure_ascii=False)})
    T("json_keys", "Liệt kê key cấp 1 của JSON object.", {"text": S},
      lambda text: {"keys": list(_json.loads(text).keys())})

    def csv_to_json(text, delimiter=","):
        rows = list(_csv.DictReader(io.StringIO(text), delimiter=delimiter))
        return {"rows": rows, "count": len(rows)}
    T("csv_to_json", "CSV → JSON.", {"text": S, "delimiter": S}, csv_to_json, required=["text"])

    def csv_stats(text, column):
        rows = list(_csv.DictReader(io.StringIO(text)))
        vals = [float(r[column]) for r in rows if r.get(column, "").strip()
                .replace(".", "", 1).replace("-", "", 1).isdigit()]
        if not vals:
            return {"error": "không có giá trị số"}
        return {"count": len(vals), "sum": sum(vals), "mean": statistics.mean(vals),
                "min": min(vals), "max": max(vals)}
    T("csv_stats", "Thống kê một cột số trong CSV.", {"text": S, "column": S}, csv_stats)

    # ── Datetime ──
    T("now_iso", "Thời gian hiện tại ISO.", {},
      lambda: {"iso": _dt.datetime.now().isoformat(timespec="seconds")})
    T("timestamp", "Unix timestamp hiện tại.", {}, lambda: {"ts": int(_dt.datetime.now().timestamp())})
    T("date_diff", "Số ngày giữa hai ngày (YYYY-MM-DD).", {"a": S, "b": S},
      lambda a, b: {"days": (_dt.date.fromisoformat(b) - _dt.date.fromisoformat(a)).days})
    T("weekday", "Thứ trong tuần của một ngày.", {"date": S},
      lambda date: {"weekday": _dt.date.fromisoformat(date).strftime("%A")})
    T("add_days", "Cộng/trừ ngày.", {"date": S, "days": I},
      lambda date, days: {"result": (_dt.date.fromisoformat(date)
                                     + _dt.timedelta(days=days)).isoformat()})

    # ── Math ──
    T("factorial", "Giai thừa n.", {"n": I}, lambda n: {"result": math.factorial(int(n))})
    T("gcd", "Ước chung lớn nhất.", {"a": I, "b": I}, lambda a, b: {"gcd": math.gcd(int(a), int(b))})
    T("lcm", "Bội chung nhỏ nhất.", {"a": I, "b": I},
      lambda a, b: {"lcm": abs(int(a) * int(b)) // math.gcd(int(a), int(b)) if a and b else 0})
    T("is_prime", "Kiểm tra số nguyên tố.", {"n": I},
      lambda n: {"prime": int(n) > 1 and all(int(n) % i for i in range(2, int(int(n) ** 0.5) + 1))})
    T("mean", "Trung bình danh sách số.", {"numbers": {"type": "array"}},
      lambda numbers: {"mean": statistics.mean(numbers)} if numbers else {"error": "rỗng"})
    T("median", "Trung vị.", {"numbers": {"type": "array"}},
      lambda numbers: {"median": statistics.median(numbers)} if numbers else {"error": "rỗng"})
    T("stdev", "Độ lệch chuẩn.", {"numbers": {"type": "array"}},
      lambda numbers: {"stdev": statistics.pstdev(numbers)} if numbers else {"error": "rỗng"})
    T("base_convert", "Đổi cơ số nguyên.", {"value": S, "from_base": I, "to_base": I},
      lambda value, from_base, to_base: {"result": _to_base(int(value, from_base), to_base)})
    T("percent", "x là bao nhiêu % của y.", {"x": {"type": "number"}, "y": {"type": "number"}},
      lambda x, y: {"percent": (x / y * 100) if y else None})

    # ── Random / ID ──
    T("uuid4", "Sinh UUID v4.", {}, lambda: {"uuid": str(_uuid.uuid4())})
    T("random_int", "Số nguyên ngẫu nhiên [a,b].", {"a": I, "b": I},
      lambda a, b: {"result": random.randint(int(a), int(b))})
    T("random_choice", "Chọn ngẫu nhiên từ danh sách.", {"items": {"type": "array"}},
      lambda items: {"choice": random.choice(items)} if items else {"error": "rỗng"})
    T("password", "Sinh mật khẩu ngẫu nhiên.", {"length": I},
      lambda length=16: {"password": "".join(random.choice(
          "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%")
          for _ in range(int(length)))}, required=[])
    T("dice", "Tung xúc xắc n mặt.", {"sides": I},
      lambda sides=6: {"roll": random.randint(1, int(sides))}, required=[])


def _to_base(n: int, base: int) -> str:
    if base < 2 or base > 36:
        return "base 2..36"
    if n == 0:
        return "0"
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    neg = n < 0
    n = abs(n)
    out = ""
    while n:
        out = digits[n % base] + out
        n //= base
    return ("-" if neg else "") + out
