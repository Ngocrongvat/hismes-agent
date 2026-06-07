"""Provider fallback offline — không gọi mạng, không cần key.

Dùng để chạy/test khi chưa cấu hình LLM. Trả lời bằng heuristic đơn giản và
có thể kích hoạt tool 'recall'/'remember'/'now' theo từ khóa để demo agent loop.
"""

from __future__ import annotations

import re

from .base import LLMProvider, ChatResult, ToolCall


class EchoProvider(LLMProvider):
    name = "echo"

    @property
    def available(self) -> bool:
        return True

    def chat(self, messages, tools=None, model=None, temperature=0.7) -> ChatResult:
        last_user = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                last_user = m.get("content") or ""
                break
        # Nếu vòng trước đã có kết quả tool → tổng kết
        if messages and messages[-1].get("role") == "tool":
            return ChatResult(text=f"(echo) Kết quả: {messages[-1].get('content','')}")

        tool_names = {t["function"]["name"] for t in (tools or []) if "function" in t}
        low = last_user.lower()
        if "remember" in low or "ghi nhớ" in low or "lưu" in low:
            if "remember" in tool_names:
                return ChatResult(tool_calls=[ToolCall("c1", "remember", {"content": last_user})],
                                  finish_reason="tool_calls")
        if "nhớ" in low or "recall" in low or "search" in low or "tìm" in low:
            if "recall" in tool_names:
                q = re.sub(r"(recall|nhớ|tìm|search)\s*", "", low).strip() or last_user
                return ChatResult(tool_calls=[ToolCall("c1", "recall", {"query": q})],
                                  finish_reason="tool_calls")
        if ("mấy giờ" in low or "ngày" in low or "time" in low or "date" in low) and "now" in tool_names:
            return ChatResult(tool_calls=[ToolCall("c1", "now", {})], finish_reason="tool_calls")

        return ChatResult(text=f"(echo, chưa cấu hình LLM) Bạn nói: {last_user}")

    def stream(self, messages, tools=None, model=None, temperature=0.7):
        res = self.chat(messages, tools=tools, model=model, temperature=temperature)
        if res.text and not res.tool_calls:
            words = res.text.split(" ")
            for i, w in enumerate(words):
                yield ("text", w + (" " if i < len(words) - 1 else ""))
        yield ("result", res)
