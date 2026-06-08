"""Automation & scheduling tools — cron parse/next, parse duration, humanize,
template render, pipeline runner (chạy chuỗi tool tuần tự). Thuần stdlib, offline.
"""

from __future__ import annotations

import datetime as _dt
import re
from .registry import Tool


def _parse_field(field: str, lo: int, hi: int) -> set[int]:
    vals: set[int] = set()
    for part in field.split(","):
        step = 1
        p = part
        if "/" in p:
            p, s = p.split("/")
            step = int(s)
        if p in ("*", ""):
            start, end = lo, hi
        elif "-" in p:
            a, b = p.split("-")
            start, end = int(a), int(b)
        else:
            start = end = int(p)
        for v in range(start, end + 1, step):
            if lo <= v <= hi:
                vals.add(v)
    return vals or set(range(lo, hi + 1))


def cron_next(expr: str, after_iso: str | None = None, max_minutes: int = 525600) -> dict:
    parts = expr.split()
    if len(parts) != 5:
        return {"error": "cron cần 5 trường: phút giờ ngày tháng thứ"}
    mins = _parse_field(parts[0], 0, 59)
    hrs = _parse_field(parts[1], 0, 23)
    doms = _parse_field(parts[2], 1, 31)
    mons = _parse_field(parts[3], 1, 12)
    dows = _parse_field(parts[4], 0, 6)   # 0 = CN
    now = (_dt.datetime.fromisoformat(after_iso) if after_iso
           else _dt.datetime.now()).replace(second=0, microsecond=0) + _dt.timedelta(minutes=1)
    for i in range(max_minutes):
        t = now + _dt.timedelta(minutes=i)
        if (t.minute in mins and t.hour in hrs and t.day in doms
                and t.month in mons and (t.weekday() + 1) % 7 in dows):
            return {"next": t.isoformat(timespec="minutes")}
    return {"error": "không tìm thấy trong khoảng cho phép"}


def register_automation(registry) -> None:
    add = registry.add
    S = {"type": "string"}
    I = {"type": "integer"}

    def T(name, desc, props, fn, required=None):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)}, fn))

    T("cron_next", "Tính lần chạy kế tiếp của biểu thức cron (5 trường).",
      {"expr": S, "after_iso": S}, lambda expr, after_iso=None: cron_next(expr, after_iso),
      required=["expr"])

    def cron_describe(expr):
        parts = expr.split()
        if len(parts) != 5:
            return {"error": "cần 5 trường"}
        names = ["phút", "giờ", "ngày", "tháng", "thứ"]
        return {"fields": dict(zip(names, parts))}
    T("cron_describe", "Mô tả các trường của biểu thức cron.", {"expr": S}, cron_describe)

    def parse_duration(text):
        total = 0
        for num, unit in re.findall(r"(\d+)\s*([dhms])", text.lower()):
            total += int(num) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[unit]
        return {"seconds": total}
    T("parse_duration", "Phân tích '2h30m' → giây.", {"text": S}, parse_duration)

    def humanize_seconds(seconds):
        seconds = int(seconds)
        parts = []
        for unit, size in (("ngày", 86400), ("giờ", 3600), ("phút", 60), ("giây", 1)):
            if seconds >= size:
                q, seconds = divmod(seconds, size)
                parts.append(f"{q} {unit}")
        return {"human": " ".join(parts) or "0 giây"}
    T("humanize_seconds", "Đổi giây → chuỗi dễ đọc.", {"seconds": I}, humanize_seconds)

    def next_weekday(weekday, after_iso=None):
        names = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
                 "t2": 0, "t3": 1, "t4": 2, "t5": 3, "t6": 4, "t7": 5, "cn": 6}
        wd = names.get(str(weekday).lower())
        if wd is None:
            return {"error": "weekday: mon..sun hoặc t2..cn"}
        d = (_dt.date.fromisoformat(after_iso) if after_iso else _dt.date.today())
        days = (wd - d.weekday()) % 7 or 7
        return {"date": (d + _dt.timedelta(days=days)).isoformat()}
    T("next_weekday", "Ngày tới của thứ trong tuần (mon..sun/t2..cn).",
      {"weekday": S, "after_iso": S}, next_weekday, required=["weekday"])

    def render_template(template, variables):
        def sub(m):
            return str(variables.get(m.group(1).strip(), m.group(0)))
        return {"result": re.sub(r"\{\{\s*(\w+)\s*\}\}", sub, template)}
    T("render_template", "Thay {{biến}} trong template bằng giá trị.",
      {"template": S, "variables": {"type": "object"}}, render_template)

    # Pipeline: chạy chuỗi tool tuần tự (steps = [{tool, args}])
    def run_pipeline(steps):
        results = []
        for step in (steps or []):
            name = step.get("tool")
            args = step.get("args", {})
            results.append({"tool": name, "result": registry.call(name, args)})
        return {"steps": len(results), "results": results}
    T("run_pipeline", "Chạy tuần tự một chuỗi tool (mỗi bước {tool, args}).",
      {"steps": {"type": "array"}}, run_pipeline)
