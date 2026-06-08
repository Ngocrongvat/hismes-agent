"""Context compression — nén hội thoại dài thành tóm tắt để giữ ngữ cảnh gọn.

Khi lịch sử vượt ngưỡng, tóm tắt phần cũ thành một đoạn (LLM nếu có, heuristic nếu
không) và chỉ giữ lại các lượt gần nhất + tóm tắt. Giúp duy trì hội thoại dài mà
không vượt context window.
"""

from __future__ import annotations


def heuristic_summary(messages: list[dict], max_chars: int = 600) -> str:
    parts = []
    for m in messages:
        role = m.get("role", "")
        content = (m.get("content") or "").strip()
        if not content:
            continue
        parts.append(f"{role}: {content}")
    joined = " | ".join(parts)
    if len(joined) > max_chars:
        joined = joined[:max_chars] + "…"
    return joined


class ContextCompressor:
    def __init__(self, provider=None, keep_recent: int = 6, threshold: int = 20,
                 keep_first: int = 2):
        self.provider = provider
        self.keep_recent = keep_recent
        self.threshold = threshold
        self.keep_first = keep_first   # giữ vài lượt đầu (ngữ cảnh nhiệm vụ)

    def maybe_compress(self, history: list[dict]) -> list[dict]:
        """Dài hơn threshold → giữ lượt đầu (task) + tóm tắt phần giữa + lượt gần nhất."""
        if len(history) <= self.threshold:
            return history
        first = history[:self.keep_first]
        recent = history[-self.keep_recent:]
        middle = history[self.keep_first:-self.keep_recent]
        if not middle:
            return history
        summary = self.summarize(middle)
        return first + [{"role": "system", "content": f"[Tóm tắt phần giữa] {summary}"}] + recent

    def summarize(self, messages: list[dict]) -> str:
        if self.provider is not None and getattr(self.provider, "name", "") != "echo":
            try:
                prompt = [
                    {"role": "system", "content": "Tóm tắt ngắn gọn cuộc hội thoại sau "
                                                  "thành các ý chính, giữ thông tin quan trọng."},
                    {"role": "user", "content": heuristic_summary(messages, max_chars=4000)},
                ]
                res = self.provider.chat(prompt, tools=None, temperature=0.2)
                if res.text:
                    return res.text
            except Exception:
                pass
        return heuristic_summary(messages)


def register_compress_tool(registry, agent) -> None:
    from ..tools.registry import Tool

    def compress_context(session: str) -> dict:
        hist = agent.store.session_history(session, limit=200)
        comp = ContextCompressor(agent.provider).summarize(hist)
        return {"session": session, "messages": len(hist), "summary": comp}

    registry.add(Tool(
        "compress_context", "Tóm tắt lịch sử một session thành đoạn ngắn.",
        {"type": "object", "properties": {"session": {"type": "string"}},
         "required": ["session"]}, compress_context))
