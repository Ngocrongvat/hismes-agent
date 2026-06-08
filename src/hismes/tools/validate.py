"""Validators & generators — email/url/luhn/isbn/ip, palindrome/anagram,
password_strength, regex_test, lorem ipsum, synthetic person, uuid5. Stdlib, offline.
"""

from __future__ import annotations

import ipaddress
import json as _json
import random
import re
import uuid as _uuid
from .registry import Tool

_LOREM = ("lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod "
          "tempor incididunt ut labore et dolore magna aliqua ut enim ad minim veniam "
          "quis nostrud exercitation ullamco laboris nisi aliquip ex ea commodo").split()
_FIRST = ["An", "Bình", "Cường", "Dung", "Hà", "Khoa", "Lan", "Minh", "Nam", "Phúc"]
_LAST = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Hồ"]


def _luhn(number: str) -> bool:
    digits = [int(d) for d in re.sub(r"\D", "", number)]
    if len(digits) < 2:
        return False
    checksum = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


def register_validate(registry) -> None:
    add = registry.add
    S = {"type": "string"}
    I = {"type": "integer"}

    def T(name, desc, props, fn, required=None):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)}, fn))

    # ── Validators ──
    T("validate_email", "Kiểm tra định dạng email.", {"email": S},
      lambda email: {"valid": bool(re.fullmatch(r"[\w.+-]+@[\w-]+\.[\w.-]+", email))})
    T("validate_url", "Kiểm tra định dạng URL.", {"url": S},
      lambda url: {"valid": bool(re.fullmatch(r"https?://[^\s/$.?#].[^\s]*", url))})
    T("validate_ip", "Kiểm tra IP hợp lệ (v4/v6).", {"ip": S}, lambda ip: _valid_ip(ip))
    T("luhn_check", "Kiểm tra số (thẻ tín dụng) theo thuật toán Luhn.", {"number": S},
      lambda number: {"valid": _luhn(number)})

    def isbn_check(isbn):
        s = re.sub(r"[\s-]", "", isbn)
        if len(s) == 10:
            if not re.fullmatch(r"\d{9}[\dXx]", s):
                return {"valid": False}
            total = sum((10 - i) * (10 if c in "Xx" else int(c)) for i, c in enumerate(s))
            return {"valid": total % 11 == 0, "type": "ISBN-10"}
        if len(s) == 13 and s.isdigit():
            total = sum((1 if i % 2 == 0 else 3) * int(c) for i, c in enumerate(s))
            return {"valid": total % 10 == 0, "type": "ISBN-13"}
        return {"valid": False}
    T("isbn_check", "Kiểm tra mã ISBN-10/13.", {"isbn": S}, isbn_check)

    T("json_valid", "Kiểm tra chuỗi JSON hợp lệ.", {"text": S}, lambda text: _json_valid(text))
    T("regex_test", "Kiểm tra một chuỗi có khớp regex không.", {"pattern": S, "text": S},
      lambda pattern, text: _regex_test(pattern, text))

    def is_palindrome(text):
        s = re.sub(r"[^a-z0-9]", "", text.lower())
        return {"palindrome": s == s[::-1]}
    T("is_palindrome", "Kiểm tra chuỗi đối xứng (bỏ dấu/khoảng).", {"text": S}, is_palindrome)

    def is_anagram(a, b):
        norm = lambda s: sorted(re.sub(r"\s", "", s.lower()))
        return {"anagram": norm(a) == norm(b)}
    T("is_anagram", "Kiểm tra hai chuỗi có là đảo chữ của nhau.", {"a": S, "b": S}, is_anagram)

    def password_strength(password):
        score = 0
        checks = {"length>=8": len(password) >= 8, "length>=12": len(password) >= 12,
                  "lower": bool(re.search(r"[a-z]", password)),
                  "upper": bool(re.search(r"[A-Z]", password)),
                  "digit": bool(re.search(r"\d", password)),
                  "symbol": bool(re.search(r"[^\w\s]", password))}
        score = sum(checks.values())
        level = "yếu" if score <= 2 else "trung bình" if score <= 4 else "mạnh"
        return {"score": score, "max": 6, "level": level, "checks": checks}
    T("password_strength", "Đánh giá độ mạnh mật khẩu.", {"password": S}, password_strength)

    # ── Generators ──
    def lorem_ipsum(words=30):
        return {"text": " ".join(random.choice(_LOREM) for _ in range(int(words))).capitalize() + "."}
    T("lorem_ipsum", "Sinh văn bản giả lorem ipsum.", {"words": I},
      lambda words=30: lorem_ipsum(words), required=[])

    def fake_person():
        first, last = random.choice(_FIRST), random.choice(_LAST)
        name = f"{last} {first}"
        email = f"{first.lower()}.{last.lower()}{random.randint(1, 99)}@example.com"
        return {"name": name, "email": email, "phone": f"09{random.randint(10**7, 10**8-1)}"}
    T("fake_person", "Sinh hồ sơ giả lập (tổng hợp, không phải người thật).", {},
      lambda: fake_person())

    def uuid5(name, namespace="dns"):
        ns = {"dns": _uuid.NAMESPACE_DNS, "url": _uuid.NAMESPACE_URL}.get(namespace, _uuid.NAMESPACE_DNS)
        return {"uuid": str(_uuid.uuid5(ns, name))}
    T("uuid5", "Sinh UUID5 xác định từ tên + namespace (dns/url).",
      {"name": S, "namespace": S}, uuid5, required=["name"])

    def dice_notation(notation):
        m = re.fullmatch(r"(\d+)d(\d+)([+-]\d+)?", notation.replace(" ", ""))
        if not m:
            return {"error": "định dạng NdM+K, vd 2d6+3"}
        count, sides, mod = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
        rolls = [random.randint(1, sides) for _ in range(count)]
        return {"rolls": rolls, "modifier": mod, "total": sum(rolls) + mod}
    T("dice_notation", "Tung xúc xắc theo ký hiệu NdM+K (vd 2d6+3).", {"notation": S}, dice_notation)


def _valid_ip(ip):
    try:
        a = ipaddress.ip_address(ip)
        return {"valid": True, "version": a.version}
    except ValueError:
        return {"valid": False}


def _json_valid(text):
    try:
        _json.loads(text)
        return {"valid": True}
    except _json.JSONDecodeError as e:
        return {"valid": False, "error": str(e)}


def _regex_test(pattern, text):
    try:
        m = re.search(pattern, text)
        return {"match": bool(m), "matched": m.group(0) if m else None}
    except re.error as e:
        return {"error": str(e)}
