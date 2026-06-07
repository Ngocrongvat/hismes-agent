"""Bộ chạy eval: gửi từng prompt vào agent, kiểm tra kết quả, tính tỉ lệ đạt.

EvalCase.check(reply, events, agent) -> bool. Bộ suite mặc định kiểm các năng lực
lõi (memory remember/recall, dùng tool, ingest/RAG) — chạy được với EchoProvider
nên deterministic và offline.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class EvalCase:
    name: str
    prompt: str
    check: Callable[[str, list, object], bool]
    setup: Callable[[object], None] | None = None


@dataclass
class EvalResult:
    name: str
    passed: bool
    reply: str
    ms: float
    error: str | None = None


class EvalHarness:
    def __init__(self, cases: list[EvalCase]):
        self.cases = cases

    def run(self, agent, session: str = "eval") -> dict:
        results: list[EvalResult] = []
        for case in self.cases:
            if case.setup:
                case.setup(agent)
            events: list = []
            t0 = time.time()
            try:
                reply = agent.chat(case.prompt, session=f"{session}:{case.name}",
                                   on_event=lambda e: events.append(e))
                ok = bool(case.check(reply, events, agent))
                results.append(EvalResult(case.name, ok, reply, (time.time() - t0) * 1000))
            except Exception as e:
                results.append(EvalResult(case.name, False, "", (time.time() - t0) * 1000, str(e)))
        passed = sum(r.passed for r in results)
        return {
            "total": len(results),
            "passed": passed,
            "pass_rate": round(passed / len(results), 3) if results else 0.0,
            "avg_ms": round(sum(r.ms for r in results) / len(results), 1) if results else 0.0,
            "cases": [{"name": r.name, "passed": r.passed, "ms": round(r.ms, 1),
                       "error": r.error} for r in results],
        }


# ── Bộ suite mặc định (echo-compatible) ──
def _used_tool(events, name) -> bool:
    return any(getattr(e, "kind", "") == "tool_call" and e.data.get("name") == name
               for e in events)


def default_suite() -> EvalHarness:
    def check_remember(reply, events, agent):
        return _used_tool(events, "remember")

    def check_recall(reply, events, agent):
        # đã remember ở setup; recall phải tìm thấy
        hits = agent.store.recall("đại dương")
        return any("đại dương" in m.content for m in hits)

    def setup_recall(agent):
        agent.store.remember("đại dương chiếm 71% bề mặt Trái Đất", tags="fact")

    def check_now(reply, events, agent):
        return _used_tool(events, "now")

    def check_ingest_recall(reply, events, agent):
        from ..memory.ingest import Ingestor
        Ingestor(agent.store).ingest_text(
            "Quang hợp biến CO2 và nước thành glucose nhờ ánh sáng.", source="bio")
        return any("Quang hợp" in m.content for m in agent.store.recall("quang hợp glucose"))

    return EvalHarness([
        EvalCase("remember", "hãy ghi nhớ: tôi sinh năm 1990", check_remember),
        EvalCase("recall", "nhớ giúp tôi về đại dương", check_recall, setup=setup_recall),
        EvalCase("now_tool", "bây giờ là mấy giờ", check_now),
        EvalCase("ingest_rag", "không cần làm gì", check_ingest_recall),
    ])
