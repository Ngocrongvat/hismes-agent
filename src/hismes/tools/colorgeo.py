"""Color, geo & advanced datetime tools — hex/rgb/hsl, contrast, haversine,
DMS, leap year, business days, age, quarter, zodiac. Stdlib, offline.
"""

from __future__ import annotations

import calendar
import datetime as _dt
import math
from .registry import Tool


def register_colorgeo(registry) -> None:
    add = registry.add
    N = {"type": "number"}
    S = {"type": "string"}
    I = {"type": "integer"}

    def T(name, desc, props, fn, required=None):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)}, fn))

    # ── Color ──
    def hex_to_rgb(hex_color):
        h = hex_color.lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) != 6:
            return {"error": "hex 3 hoặc 6 ký tự"}
        return {"r": int(h[0:2], 16), "g": int(h[2:4], 16), "b": int(h[4:6], 16)}
    T("hex_to_rgb", "Đổi màu hex → RGB.", {"hex_color": S}, hex_to_rgb)

    T("rgb_to_hex", "Đổi RGB → hex.", {"r": I, "g": I, "b": I},
      lambda r, g, b: {"hex": "#{:02x}{:02x}{:02x}".format(int(r), int(g), int(b))})

    def rgb_to_hsl(r, g, b):
        r, g, b = r / 255, g / 255, b / 255
        mx, mn = max(r, g, b), min(r, g, b)
        l = (mx + mn) / 2
        if mx == mn:
            h = s = 0.0
        else:
            d = mx - mn
            s = d / (2 - mx - mn) if l > 0.5 else d / (mx + mn)
            if mx == r:
                h = (g - b) / d + (6 if g < b else 0)
            elif mx == g:
                h = (b - r) / d + 2
            else:
                h = (r - g) / d + 4
            h /= 6
        return {"h": round(h * 360, 1), "s": round(s * 100, 1), "l": round(l * 100, 1)}
    T("rgb_to_hsl", "Đổi RGB → HSL.", {"r": I, "g": I, "b": I}, rgb_to_hsl)

    def luminance(r, g, b):
        def lin(c):
            c /= 255
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)

    def contrast_ratio(hex1, hex2):
        def to_rgb(h):
            h = h.lstrip("#")
            return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
        try:
            l1, l2 = luminance(*to_rgb(hex1)), luminance(*to_rgb(hex2))
        except ValueError:
            return {"error": "hex 6 ký tự"}
        ratio = (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)
        return {"ratio": round(ratio, 2),
                "wcag_aa": ratio >= 4.5, "wcag_aaa": ratio >= 7}
    T("color_contrast", "Tỉ lệ tương phản WCAG giữa hai màu hex.", {"hex1": S, "hex2": S},
      contrast_ratio)

    # ── Geo ──
    def haversine(lat1, lon1, lat2, lon2):
        R = 6371.0
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dl = math.radians(lon2 - lon1)
        a = math.sin(dphi/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
        return {"km": round(2 * R * math.asin(math.sqrt(a)), 3)}
    T("haversine", "Khoảng cách hai tọa độ (km).",
      {"lat1": N, "lon1": N, "lat2": N, "lon2": N}, haversine)

    def bearing(lat1, lon1, lat2, lon2):
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dl = math.radians(lon2 - lon1)
        x = math.sin(dl) * math.cos(p2)
        y = math.cos(p1)*math.sin(p2) - math.sin(p1)*math.cos(p2)*math.cos(dl)
        return {"bearing_deg": round((math.degrees(math.atan2(x, y)) + 360) % 360, 1)}
    T("bearing", "Phương vị từ điểm 1 đến điểm 2 (độ).",
      {"lat1": N, "lon1": N, "lat2": N, "lon2": N}, bearing)

    def dd_to_dms(decimal):
        d = int(abs(decimal))
        m_full = (abs(decimal) - d) * 60
        m = int(m_full)
        s = round((m_full - m) * 60, 2)
        sign = "-" if decimal < 0 else ""
        return {"dms": f"{sign}{d}°{m}'{s}\""}
    T("dd_to_dms", "Đổi tọa độ thập phân → độ/phút/giây.", {"decimal": N}, dd_to_dms)

    # ── Datetime nâng cao ──
    T("is_leap_year", "Năm nhuận?", {"year": I},
      lambda year: {"leap": calendar.isleap(int(year))})
    T("days_in_month", "Số ngày trong tháng.", {"year": I, "month": I},
      lambda year, month: {"days": calendar.monthrange(int(year), int(month))[1]})

    def age(birthdate):
        try:
            b = _dt.date.fromisoformat(birthdate)
        except ValueError as e:
            return {"error": str(e)}
        t = _dt.date.today()
        years = t.year - b.year - ((t.month, t.day) < (b.month, b.day))
        return {"years": years}
    T("age", "Tính tuổi từ ngày sinh (YYYY-MM-DD).", {"birthdate": S}, age)

    def business_days(start, end):
        try:
            a = _dt.date.fromisoformat(start)
            b = _dt.date.fromisoformat(end)
        except ValueError as e:
            return {"error": str(e)}
        if b < a:
            a, b = b, a
        days = sum(1 for i in range((b - a).days + 1)
                   if (a + _dt.timedelta(days=i)).weekday() < 5)
        return {"business_days": days}
    T("business_days", "Số ngày làm việc (T2–T6) giữa hai ngày.", {"start": S, "end": S},
      business_days)

    def quarter_of(date):
        try:
            d = _dt.date.fromisoformat(date)
        except ValueError as e:
            return {"error": str(e)}
        return {"quarter": (d.month - 1) // 3 + 1, "year": d.year}
    T("quarter_of", "Quý của một ngày.", {"date": S}, quarter_of)

    def week_number(date):
        try:
            d = _dt.date.fromisoformat(date)
        except ValueError as e:
            return {"error": str(e)}
        return {"week": d.isocalendar()[1], "weekday": d.strftime("%A")}
    T("week_number", "Số tuần ISO của một ngày.", {"date": S}, week_number)

    def zodiac_sign(month, day):
        signs = [(1, 20, "Ma Kết"), (2, 19, "Bảo Bình"), (3, 21, "Song Ngư"),
                 (4, 20, "Bạch Dương"), (5, 21, "Kim Ngưu"), (6, 21, "Song Tử"),
                 (7, 23, "Cự Giải"), (8, 23, "Sư Tử"), (9, 23, "Xử Nữ"),
                 (10, 23, "Thiên Bình"), (11, 22, "Bọ Cạp"), (12, 22, "Nhân Mã"),
                 (12, 31, "Ma Kết")]
        for m, d, name in signs:
            if (month, day) <= (m, d):
                return {"zodiac": name}
        return {"zodiac": "Ma Kết"}
    T("zodiac_sign", "Cung hoàng đạo theo tháng/ngày.", {"month": I, "day": I}, zodiac_sign)
