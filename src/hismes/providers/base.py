"""Giao diện provider chuẩn hóa (model-agnostic)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ChatResult:
    """Kết quả chuẩn hóa từ một lần gọi model."""
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str = "stop"   # "stop" | "tool_calls"
    raw: Any = None

    @property
    def wants_tools(self) -> bool:
        return bool(self.tool_calls)


class LLMProvider(ABC):
    name: str = "base"

    @property
    @abstractmethod
    def available(self) -> bool:
        ...

    @abstractmethod
    def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        model: str | None = None,
        temperature: float = 0.7,
    ) -> ChatResult:
        """messages: định dạng OpenAI chat (role/content/tool_calls/tool_call_id)."""
        ...

    def stream(self, messages, tools=None, model=None, temperature=0.7):
        """Generator: yield ("text", delta) cho từng mẩu, kết thúc ("result", ChatResult).

        Mặc định không streaming — gọi chat() rồi phát một lần. Provider hỗ trợ
        streaming nên override để phát token tăng dần.
        """
        res = self.chat(messages, tools=tools, model=model, temperature=temperature)
        if res.text:
            yield ("text", res.text)
        yield ("result", res)
