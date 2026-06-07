"""Tracer tối giản — ghi span (tên, loại, thời lượng, metadata) vào ring buffer.

Dùng để quan sát mỗi lần gọi LLM / tool: thời gian, lỗi, kích thước. Thread-safe.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field, asdict
from pathlib import Path


@dataclass
class Span:
    id: str
    name: str
    kind: str                 # "llm" | "tool" | "agent" | ...
    start: float
    end: float | None = None
    ms: float | None = None
    error: str | None = None
    meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class Tracer:
    def __init__(self, capacity: int = 500, enabled: bool = True,
                 store_path: str | None = None, max_lines: int = 5000):
        self._spans: deque[Span] = deque(maxlen=capacity)
        self._lock = threading.Lock()
        self.enabled = enabled
        self._store = Path(store_path) if store_path else None
        self._max_lines = max_lines
        self._writes = 0

    def _persist(self, span: "Span") -> None:
        if not self._store:
            return
        try:
            self._store.parent.mkdir(parents=True, exist_ok=True)
            with self._store.open("a", encoding="utf-8") as f:
                f.write(json.dumps(span.to_dict(), ensure_ascii=False) + "\n")
            self._writes += 1
            if self._max_lines and self._writes % 200 == 0:
                self._rotate()
        except OSError:
            pass

    def _rotate(self) -> None:
        """Giữ lại nửa cuối khi file vượt max_lines (chống phình vô hạn)."""
        try:
            lines = self._store.read_text(encoding="utf-8").splitlines()
            if len(lines) > self._max_lines:
                keep = lines[-(self._max_lines // 2):]
                self._store.write_text("\n".join(keep) + "\n", encoding="utf-8")
        except OSError:
            pass

    class _Ctx:
        def __init__(self, tracer, span):
            self.tracer = tracer
            self.span = span

        def __enter__(self):
            return self.span

        def __exit__(self, exc_type, exc, tb):
            self.span.end = time.time()
            self.span.ms = round((self.span.end - self.span.start) * 1000, 2)
            if exc is not None:
                self.span.error = f"{exc_type.__name__}: {exc}"
            self.tracer._persist(self.span)
            return False   # không nuốt exception

    def span(self, name: str, kind: str = "tool", **meta) -> "_Ctx":
        sp = Span(id=uuid.uuid4().hex[:8], name=name, kind=kind,
                  start=time.time(), meta=meta)
        if self.enabled:
            with self._lock:
                self._spans.append(sp)
        return Tracer._Ctx(self, sp)

    def recent(self, limit: int = 50) -> list[dict]:
        with self._lock:
            items = list(self._spans)[-limit:]
        return [s.to_dict() for s in reversed(items)]

    def stats(self) -> dict:
        with self._lock:
            spans = list(self._spans)
        by_kind: dict[str, int] = {}
        total_ms = 0.0
        errors = 0
        for s in spans:
            by_kind[s.kind] = by_kind.get(s.kind, 0) + 1
            total_ms += s.ms or 0.0
            if s.error:
                errors += 1
        return {"spans": len(spans), "by_kind": by_kind,
                "total_ms": round(total_ms, 1), "errors": errors}

    def clear(self) -> None:
        with self._lock:
            self._spans.clear()

    def load_persisted(self, limit: int = 100) -> list[dict]:
        """Đọc các span đã ghi ra đĩa (JSONL), mới nhất trước."""
        if not self._store or not self._store.exists():
            return []
        out = []
        try:
            lines = self._store.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        for line in lines[-limit:]:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return list(reversed(out))
