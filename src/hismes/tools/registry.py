"""Đăng ký và thực thi tool. Schema theo chuẩn OpenAI function-calling."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict           # JSON Schema (object)
    handler: Callable[..., Any]
    dangerous: bool = False    # cần xin phép trước khi chạy

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def tool(name: str, description: str, parameters: dict | None = None, dangerous: bool = False):
    """Decorator đánh dấu một hàm là tool."""
    def deco(fn: Callable) -> Callable:
        fn._tool = Tool(  # type: ignore[attr-defined]
            name=name, description=description,
            parameters=parameters or {"type": "object", "properties": {}},
            handler=fn, dangerous=dangerous,
        )
        return fn
    return deco


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def add(self, t: Tool) -> None:
        self._tools[t.name] = t

    def add_function(self, fn: Callable) -> None:
        meta = getattr(fn, "_tool", None)
        if meta is None:
            raise ValueError(f"{fn} chưa được đánh dấu @tool")
        self.add(meta)

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def schemas(self, only: list[str] | None = None) -> list[dict]:
        items = self._tools.values()
        if only is not None:
            only_set = set(only)
            items = [t for t in items if t.name in only_set]
        return [t.schema() for t in items]

    @staticmethod
    def _tokens(text: str) -> set[str]:
        import re
        return set(re.findall(r"\w+", (text or "").lower(), re.UNICODE))

    def search(self, query: str, limit: int = 10) -> list[dict]:
        """Xếp hạng tool theo độ trùng từ khóa với (tên + mô tả)."""
        qt = self._tokens(query)
        scored = []
        for t in self._tools.values():
            tt = self._tokens(t.name + " " + t.description)
            overlap = len(qt & tt)
            if overlap:
                scored.append((overlap, t))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"name": t.name, "description": t.description} for _, t in scored[:limit]]

    def select(self, query: str, limit: int = 20, always: set[str] | None = None) -> list[str]:
        """Chọn tập tool gửi cho LLM: luôn gồm `always` + top liên quan tới query."""
        always = always or set()
        chosen = [n for n in always if n in self._tools]
        for hit in self.search(query, limit=limit * 2):
            if hit["name"] not in chosen:
                chosen.append(hit["name"])
            if len(chosen) >= limit:
                break
        return chosen

    def call(self, name: str, arguments: dict) -> Any:
        t = self._tools.get(name)
        if t is None:
            return {"error": f"unknown tool: {name}"}
        try:
            return t.handler(**(arguments or {}))
        except TypeError as e:
            return {"error": f"bad arguments for {name}: {e}"}
        except Exception as e:  # tool nào lỗi cũng không làm sập agent loop
            return {"error": f"{type(e).__name__}: {e}"}

    def __len__(self) -> int:
        return len(self._tools)
