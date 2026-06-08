"""Finance & cryptography-lite tools — máy tính tài chính + mã hóa cổ điển.

Tài chính: lãi kép/đơn, trả góp, NPV/IRR-lite, ROI, CAGR, margin, tip/discount/tax.
Mã hóa cổ điển: caesar, vigenere, atbash, xor, base32. Thuần stdlib, offline.
"""

from __future__ import annotations

import base64
from .registry import Tool


def register_finance(registry) -> None:
    add = registry.add
    N = {"type": "number"}
    S = {"type": "string"}
    I = {"type": "integer"}

    def T(name, desc, props, fn, required=None):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)}, fn))

    # ── Tài chính ──
    T("compound_interest", "Lãi kép: principal sau n kỳ, lãi suất r (vd 0.05).",
      {"principal": N, "rate": N, "periods": I},
      lambda principal, rate, periods: {"amount": round(principal * (1 + rate) ** periods, 2),
                                        "interest": round(principal * ((1 + rate) ** periods - 1), 2)})
    T("simple_interest", "Lãi đơn.", {"principal": N, "rate": N, "periods": I},
      lambda principal, rate, periods: {"interest": round(principal * rate * periods, 2),
                                        "amount": round(principal * (1 + rate * periods), 2)})

    def loan_payment(principal, annual_rate, months):
        r = annual_rate / 12
        if r == 0:
            pay = principal / months
        else:
            pay = principal * r * (1 + r) ** months / ((1 + r) ** months - 1)
        return {"monthly_payment": round(pay, 2), "total": round(pay * months, 2),
                "total_interest": round(pay * months - principal, 2)}
    T("loan_payment", "Trả góp đều hàng tháng (annuity).",
      {"principal": N, "annual_rate": N, "months": I}, loan_payment)

    T("future_value", "Giá trị tương lai của dòng tiền đều (annuity).",
      {"payment": N, "rate": N, "periods": I},
      lambda payment, rate, periods: {"fv": round(
          payment * (((1 + rate) ** periods - 1) / rate) if rate else payment * periods, 2)})

    def npv(rate, cashflows):
        return {"npv": round(sum(cf / (1 + rate) ** i for i, cf in enumerate(cashflows)), 2)}
    T("npv", "Giá trị hiện tại ròng của chuỗi dòng tiền (cashflows[0] thường âm).",
      {"rate": N, "cashflows": {"type": "array"}}, npv)

    T("roi", "Lợi suất đầu tư (%).", {"gain": N, "cost": N},
      lambda gain, cost: {"roi_percent": round((gain - cost) / cost * 100, 2) if cost else None})

    def cagr(begin, end, years):
        if begin <= 0 or years <= 0:
            return {"error": "begin>0, years>0"}
        return {"cagr_percent": round(((end / begin) ** (1 / years) - 1) * 100, 2)}
    T("cagr", "Tốc độ tăng trưởng kép hằng năm (%).", {"begin": N, "end": N, "years": N}, cagr)

    T("profit_margin", "Biên lợi nhuận (%).", {"revenue": N, "cost": N},
      lambda revenue, cost: {"margin_percent": round((revenue - cost) / revenue * 100, 2)
                             if revenue else None})
    T("percentage_change", "Phần trăm thay đổi từ old → new.", {"old": N, "new": N},
      lambda old, new: {"change_percent": round((new - old) / old * 100, 2) if old else None})
    T("tip", "Tính tiền tip + tổng.", {"amount": N, "percent": N},
      lambda amount, percent=15: {"tip": round(amount * percent / 100, 2),
                                  "total": round(amount * (1 + percent / 100), 2)}, required=["amount"])
    T("discount", "Giá sau giảm.", {"price": N, "percent": N},
      lambda price, percent: {"final": round(price * (1 - percent / 100), 2),
                              "saved": round(price * percent / 100, 2)})
    T("tax", "Cộng thuế vào giá.", {"amount": N, "rate": N},
      lambda amount, rate: {"tax": round(amount * rate / 100, 2),
                            "total": round(amount * (1 + rate / 100), 2)})

    def convert_currency(amount, rate):
        return {"result": round(amount * rate, 2)}
    T("convert_currency", "Đổi tiền theo tỉ giá cho trước (amount × rate).",
      {"amount": N, "rate": N}, convert_currency)

    # ── Mã hóa cổ điển ──
    def caesar(text, shift=3):
        out = []
        for c in text:
            if c.isalpha():
                base = ord("A") if c.isupper() else ord("a")
                out.append(chr((ord(c) - base + shift) % 26 + base))
            else:
                out.append(c)
        return {"result": "".join(out)}
    T("caesar_cipher", "Mã hóa Caesar (dịch shift; giải mã dùng shift âm).",
      {"text": S, "shift": I}, caesar, required=["text"])

    def vigenere(text, key, decrypt=False):
        if not key.isalpha():
            return {"error": "key phải là chữ cái"}
        out, ki = [], 0
        for c in text:
            if c.isalpha():
                base = ord("A") if c.isupper() else ord("a")
                k = ord(key[ki % len(key)].lower()) - ord("a")
                if decrypt:
                    k = -k
                out.append(chr((ord(c) - base + k) % 26 + base))
                ki += 1
            else:
                out.append(c)
        return {"result": "".join(out)}
    T("vigenere_cipher", "Mã hóa/giải mã Vigenère.",
      {"text": S, "key": S, "decrypt": {"type": "boolean"}}, vigenere, required=["text", "key"])

    def atbash(text):
        out = []
        for c in text:
            if c.isalpha():
                base = ord("A") if c.isupper() else ord("a")
                out.append(chr(base + 25 - (ord(c) - base)))
            else:
                out.append(c)
        return {"result": "".join(out)}
    T("atbash_cipher", "Mã hóa Atbash (đảo bảng chữ cái).", {"text": S}, atbash)

    def xor_cipher(text, key):
        raw = bytes(b ^ ord(key[i % len(key)]) for i, b in enumerate(text.encode()))
        return {"hex": raw.hex()}
    T("xor_cipher", "XOR chuỗi với key, trả hex.", {"text": S, "key": S}, xor_cipher)

    T("base32_encode", "Mã hóa base32.", {"text": S},
      lambda text: {"result": base64.b32encode(text.encode()).decode()})
    T("base32_decode", "Giải mã base32.", {"text": S},
      lambda text: {"result": base64.b32decode(text).decode(errors="replace")})
