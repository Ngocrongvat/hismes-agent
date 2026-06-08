"""Productivity tools — todo list bền vững (JSON), Eisenhower, Pomodoro, markdown
table, checklist. Stdlib, offline.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from .registry import Tool


class TodoStore:
    def __init__(self, path: str):
        self.path = Path(path)
        self._items = self._load()

    def _load(self):
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return []
        return []

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._items, ensure_ascii=False, indent=2),
                             encoding="utf-8")

    def add(self, text, priority=2):
        item = {"id": (max((i["id"] for i in self._items), default=0) + 1),
                "text": text, "priority": priority, "done": False, "ts": time.time()}
        self._items.append(item); self._save()
        return item

    def list(self, include_done=False):
        items = [i for i in self._items if include_done or not i["done"]]
        return sorted(items, key=lambda i: (i["done"], i["priority"], i["id"]))

    def done(self, task_id):
        for i in self._items:
            if i["id"] == task_id:
                i["done"] = True; self._save()
                return i
        return None

    def clear_done(self):
        n = len(self._items)
        self._items = [i for i in self._items if not i["done"]]
        self._save()
        return n - len(self._items)


def register_productivity(registry, data_dir: str = ".") -> None:
    store = TodoStore(f"{data_dir}/todos.json")
    add = registry.add
    S = {"type": "string"}
    I = {"type": "integer"}

    def T(name, desc, props, fn, required=None):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)}, fn))

    T("todo_add", "Thêm việc cần làm (priority 1 cao→3 thấp).", {"text": S, "priority": I},
      lambda text, priority=2: {"added": store.add(text, priority)}, required=["text"])
    T("todo_list", "Liệt kê việc cần làm.", {"include_done": {"type": "boolean"}},
      lambda include_done=False: {"todos": store.list(include_done)}, required=[])
    T("todo_done", "Đánh dấu hoàn thành theo id.", {"task_id": I},
      lambda task_id: {"done": store.done(task_id) or "không tìm thấy"})
    T("todo_clear_done", "Xóa các việc đã hoàn thành.", {},
      lambda: {"removed": store.clear_done()})

    # ── Stateless ──
    def eisenhower(tasks):
        """tasks = [{text, urgent(bool), important(bool)}] → 4 nhóm."""
        q = {"do_now": [], "schedule": [], "delegate": [], "drop": []}
        for t in (tasks or []):
            u, im = bool(t.get("urgent")), bool(t.get("important"))
            key = ("do_now" if u and im else "schedule" if im else
                   "delegate" if u else "drop")
            q[key].append(t.get("text", ""))
        return q
    T("eisenhower", "Phân loại việc theo ma trận Eisenhower (urgent/important).",
      {"tasks": {"type": "array"}}, eisenhower)

    def pomodoro_plan(total_minutes, focus=25, brk=5):
        cycles = max(1, total_minutes // (focus + brk))
        return {"cycles": cycles, "focus_min": focus, "break_min": brk,
                "total_focus": cycles * focus,
                "schedule": [f"Pomodoro {i+1}: {focus}p làm + {brk}p nghỉ" for i in range(cycles)]}
    T("pomodoro_plan", "Lập lịch Pomodoro cho tổng thời gian.",
      {"total_minutes": I, "focus": I, "break": I},
      lambda total_minutes, focus=25, **k: pomodoro_plan(total_minutes, focus, k.get("break", 5)),
      required=["total_minutes"])

    def markdown_table(headers, rows):
        head = "| " + " | ".join(map(str, headers)) + " |"
        sep = "| " + " | ".join("---" for _ in headers) + " |"
        body = "\n".join("| " + " | ".join(map(str, r)) + " |" for r in rows)
        return {"markdown": f"{head}\n{sep}\n{body}"}
    T("markdown_table", "Tạo bảng Markdown từ headers + rows.",
      {"headers": {"type": "array"}, "rows": {"type": "array"}}, markdown_table)

    def checklist(items):
        return {"markdown": "\n".join(f"- [ ] {i}" for i in (items or []))}
    T("checklist", "Tạo checklist Markdown.", {"items": {"type": "array"}}, checklist)
