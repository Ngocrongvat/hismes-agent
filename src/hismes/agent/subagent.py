"""Subagent — chạy nhiều workstream song song (giống Hermes spawn subagents).

Mỗi task chạy trên một session riêng biệt qua ThreadPoolExecutor; dùng chung
provider/tools/memory của agent cha nhưng ngữ cảnh hội thoại tách biệt. Kết quả
được tổng hợp lại cho agent cha.
"""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

_depth = threading.local()
MAX_DEPTH = 1   # subagent KHÔNG được spawn subagent (tránh đệ quy vô hạn)


@dataclass
class SubagentResult:
    task: str
    session: str
    output: str
    error: str | None = None


class SubagentRunner:
    def __init__(self, agent, max_workers: int = 4):
        self.agent = agent
        self.max_workers = max_workers

    def run_parallel(self, tasks: list[str]) -> list[SubagentResult]:
        results: list[SubagentResult] = []
        if not tasks:
            return results
        workers = min(self.max_workers, len(tasks))

        parent_depth = getattr(_depth, "value", 0)

        def work(task: str) -> SubagentResult:
            session = f"sub:{uuid.uuid4().hex[:8]}"
            _depth.value = parent_depth + 1   # đánh dấu đang ở trong subagent
            try:
                out = self.agent.chat(task, session=session)
                return SubagentResult(task=task, session=session, output=out)
            except Exception as e:  # subagent lỗi không làm sập cả nhóm
                return SubagentResult(task=task, session=session, output="", error=str(e))
            finally:
                _depth.value = parent_depth

        with ThreadPoolExecutor(max_workers=workers) as ex:
            futures = {ex.submit(work, t): t for t in tasks}
            for fut in as_completed(futures):
                results.append(fut.result())
        # Giữ thứ tự theo input
        order = {t: i for i, t in enumerate(tasks)}
        results.sort(key=lambda r: order.get(r.task, 0))
        return results


def register_subagent_tool(agent) -> None:
    """Đăng ký tool 'spawn_subagents' để LLM tự chia việc song song."""
    from ..tools.registry import Tool

    runner = SubagentRunner(agent)

    def spawn_subagents(tasks: list) -> dict:
        if getattr(_depth, "value", 0) >= MAX_DEPTH:
            return {"error": "subagent không được spawn subagent (giới hạn độ sâu)"}
        if isinstance(tasks, str):
            tasks = [tasks]
        tasks = [str(t) for t in (tasks or [])]
        results = runner.run_parallel(tasks)
        return {"results": [
            {"task": r.task, "output": r.output, "error": r.error} for r in results
        ]}

    agent.tools.add(Tool(
        name="spawn_subagents",
        description="Chạy song song nhiều nhiệm vụ con độc lập, mỗi nhiệm vụ là một "
                    "subagent riêng. Dùng khi cần xử lý nhiều việc cùng lúc.",
        parameters={
            "type": "object",
            "properties": {
                "tasks": {"type": "array", "items": {"type": "string"},
                          "description": "Danh sách mô tả nhiệm vụ con."},
            },
            "required": ["tasks"],
        },
        handler=spawn_subagents,
    ))
