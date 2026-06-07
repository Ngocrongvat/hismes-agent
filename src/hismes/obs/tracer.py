"""Tracer tối giản — ghi span (tên, loại, thời lượng, metadata) vào ring buffer.

Dùng để quan sát mỗi lần gọi LLM / tool: thời gian, lỗi, kích thước. Thread-safe.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field, asdict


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
    def __init__(self, capacity: int = 500, enabled: bool = True):
        self._spans: deque[Span] = deque(maxlen=capacity)
        self._lock = threading.Lock()
        self.enabled = enabled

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
