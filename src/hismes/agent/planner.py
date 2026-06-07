"""Multi-step planner — chia mục tiêu lớn thành các bước rồi thực thi tuần tự.

plan(goal): nếu provider thật → yêu cầu LLM liệt kê bước (đánh số); nếu không
(EchoProvider) → heuristic tách theo dấu phân cách. execute(goal): chạy từng bước
qua agent.chat, nối ngữ cảnh, tổng hợp kết quả.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field

_active = threading.local()   # chống lồng plan_and_execute trong chính nó


@dataclass
class PlanResult:
    goal: str
    steps: list[str]
    outputs: list[str] = field(default_factory=list)
    summary: str = ""


_SPLIT = re.compile(r"\s*(?:;|\bvà\b|\bthen\b|\bsau đó\b|\n)\s*", re.IGNORECASE)


def _heuristic_steps(goal: str) -> list[str]:
    # Tách theo dấu liệt kê/đánh số trước
    lines = [re.sub(r"^\s*\d+[\.\)]\s*", "", l).strip()
             for l in goal.splitlines() if l.strip()]
    if len(lines) > 1:
        return lines
    parts = [p.strip() for p in _SPLIT.split(goal) if p.strip()]
    return parts or [goal]


class Planner:
    def __init__(self, agent):
        self.agent = agent

    def plan(self, goal: str) -> list[str]:
        prov = self.agent.provider
        if getattr(prov, "name", "") == "echo":
            return _heuristic_steps(goal)
        # LLM: yêu cầu danh sách bước đánh số, không dùng tool
        msg = [
            {"role": "system", "content": "Bạn là planner. Trả về CHỈ danh sách các "
                                          "bước hành động, mỗi bước một dòng, đánh số."},
            {"role": "user", "content": f"Mục tiêu: {goal}"},
        ]
        try:
            res = prov.chat(msg, tools=None, model=self.agent.config.model, temperature=0.3)
            steps = _heuristic_steps(res.text)
            return steps or [goal]
        except Exception:
            return _heuristic_steps(goal)

    def execute(self, goal: str, session: str = "plan") -> PlanResult:
        steps = self.plan(goal)
        pr = PlanResult(goal=goal, steps=steps)
        with self.agent.tracer.span("planner.execute", kind="agent", steps=len(steps)):
            for i, step in enumerate(steps, 1):
                prompt = f"[Bước {i}/{len(steps)} của mục tiêu: {goal}]\n{step}"
                out = self.agent.chat(prompt, session=f"{session}")
                pr.outputs.append(out)
        pr.summary = f"Hoàn thành {len(steps)} bước cho: {goal}"
        return pr

    def execute_stream(self, goal: str, session: str = "plan"):
        """Generator phát sự kiện theo từng bước: plan → step_start → step_output → done."""
        steps = self.plan(goal)
        yield {"event": "plan", "steps": steps}
        outputs = []
        for i, step in enumerate(steps, 1):
            yield {"event": "step_start", "index": i, "total": len(steps), "step": step}
            prompt = f"[Bước {i}/{len(steps)} của mục tiêu: {goal}]\n{step}"
            with self.agent.tracer.span("planner.step", kind="agent", index=i):
                out = self.agent.chat(prompt, session=session)
            outputs.append(out)
            yield {"event": "step_output", "index": i, "output": out}
        yield {"event": "done", "summary": f"Hoàn thành {len(steps)} bước", "outputs": outputs}


def register_planner_tool(agent) -> None:
    from ..tools.registry import Tool
    planner = Planner(agent)
    agent.planner = planner   # để web/CLI dùng execute_stream

    def plan_and_execute(goal: str) -> dict:
        if getattr(_active, "on", False):
            return {"error": "plan_and_execute không được gọi lồng nhau"}
        _active.on = True
        try:
            pr = planner.execute(goal)
        finally:
            _active.on = False
        return {"goal": pr.goal, "steps": pr.steps,
                "outputs": pr.outputs, "summary": pr.summary}

    agent.tools.add(Tool(
        "plan_and_execute",
        "Lập kế hoạch nhiều bước cho một mục tiêu phức tạp rồi thực thi tuần tự.",
        {"type": "object", "properties": {"goal": {"type": "string"}}, "required": ["goal"]},
        plan_and_execute,
    ))
