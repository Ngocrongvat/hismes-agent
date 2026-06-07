"""Bộ tool nền tảng. Một số tool cần `store` (memory) nên được dựng qua factory."""

from __future__ import annotations

import datetime as _dt
import json
import subprocess
import urllib.request
from pathlib import Path

from .registry import Tool, ToolRegistry


def register_builtin(registry: ToolRegistry, store=None, workdir: str = ".") -> None:
    work = Path(workdir).resolve()

    # ── Thời gian ──
    def now() -> dict:
        n = _dt.datetime.now()
        return {"iso": n.isoformat(timespec="seconds"), "weekday": n.strftime("%A")}

    registry.add(Tool("now", "Lấy ngày giờ hiện tại.",
                      {"type": "object", "properties": {}}, now))

    # ── Tính toán an toàn ──
    def calculate(expression: str) -> dict:
        import ast, operator as op
        ops = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
               ast.Pow: op.pow, ast.Mod: op.mod, ast.USub: op.neg, ast.FloorDiv: op.floordiv}

        def ev(node):
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                return node.value
            if isinstance(node, ast.BinOp):
                return ops[type(node.op)](ev(node.left), ev(node.right))
            if isinstance(node, ast.UnaryOp):
                return ops[type(node.op)](ev(node.operand))
            raise ValueError("biểu thức không hợp lệ")
        return {"result": ev(ast.parse(expression, mode="eval").body)}

    registry.add(Tool("calculate", "Tính một biểu thức số học (an toàn, không eval Python).",
                      {"type": "object",
                       "properties": {"expression": {"type": "string"}},
                       "required": ["expression"]}, calculate))

    # ── File ──
    def _safe(path: str) -> Path:
        p = (work / path).resolve()
        if not str(p).startswith(str(work)):
            raise ValueError("đường dẫn ngoài thư mục làm việc")
        return p

    def read_file(path: str) -> dict:
        return {"content": _safe(path).read_text(encoding="utf-8")}

    def write_file(path: str, content: str) -> dict:
        p = _safe(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(str(content), encoding="utf-8")
        return {"ok": True, "bytes": len(str(content))}

    def list_dir(path: str = ".") -> dict:
        p = _safe(path)
        return {"entries": sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir())}

    registry.add(Tool("read_file", "Đọc nội dung file (trong thư mục làm việc).",
                      {"type": "object", "properties": {"path": {"type": "string"}},
                       "required": ["path"]}, read_file))
    registry.add(Tool("write_file", "Ghi nội dung ra file (trong thư mục làm việc).",
                      {"type": "object",
                       "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                       "required": ["path", "content"]}, write_file, dangerous=True))
    registry.add(Tool("list_dir", "Liệt kê file/thư mục.",
                      {"type": "object", "properties": {"path": {"type": "string"}}}, list_dir))

    # ── HTTP GET ──
    def http_get(url: str) -> dict:
        if not url.startswith(("http://", "https://")):
            return {"error": "url phải bắt đầu http(s)://"}
        req = urllib.request.Request(url, headers={"User-Agent": "Hismes-Agent"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read(200_000).decode(errors="replace")
        return {"status": 200, "body": body[:10000]}

    registry.add(Tool("http_get", "Tải nội dung một URL (GET).",
                      {"type": "object", "properties": {"url": {"type": "string"}},
                       "required": ["url"]}, http_get, dangerous=True))

    # ── Shell (nguy hiểm, cần xin phép) ──
    def shell(command: str) -> dict:
        proc = subprocess.run(command, shell=True, capture_output=True, text=True,
                              timeout=60, cwd=str(work))
        return {"code": proc.returncode,
                "stdout": proc.stdout[:8000], "stderr": proc.stderr[:4000]}

    registry.add(Tool("shell", "Chạy lệnh shell trong thư mục làm việc.",
                      {"type": "object", "properties": {"command": {"type": "string"}},
                       "required": ["command"]}, shell, dangerous=True))

    # ── Memory tools (cần store) ──
    if store is not None:
        def remember(content: str, tags: str = "") -> dict:
            rid = store.remember(content, tags)
            return {"ok": True, "id": rid}

        def recall(query: str, limit: int = 5) -> dict:
            hits = store.hybrid_recall(query, limit)   # FTS5 + semantic vector
            return {"results": [{"content": m.content, "tags": m.tags, "score": round(m.score, 3)}
                                for m in hits]}

        def set_profile(key: str, value: str) -> dict:
            store.set_profile(key, value)
            return {"ok": True}

        registry.add(Tool("remember", "Lưu một mẩu thông tin vào bộ nhớ dài hạn.",
                          {"type": "object",
                           "properties": {"content": {"type": "string"}, "tags": {"type": "string"}},
                           "required": ["content"]}, remember))
        registry.add(Tool("recall", "Tìm trong bộ nhớ dài hạn (full-text).",
                          {"type": "object",
                           "properties": {"query": {"type": "string"},
                                          "limit": {"type": "integer"}},
                           "required": ["query"]}, recall))
        registry.add(Tool("set_profile", "Ghi nhớ một thuộc tính hồ sơ người dùng (key/value).",
                          {"type": "object",
                           "properties": {"key": {"type": "string"}, "value": {"type": "string"}},
                           "required": ["key", "value"]}, set_profile))
