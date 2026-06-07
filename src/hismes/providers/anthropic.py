"""Anthropic native adapter (Messages API) — bổ sung bên cạnh OpenAI-compatible.

Dùng urllib (zero-dep). Chuẩn hóa response về ChatResult chung (text + tool_calls).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .base import LLMProvider, ChatResult, ToolCall


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str = "claude-3-5-sonnet-20241022",
                 base_url: str = "https://api.anthropic.com"):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def _to_anthropic(self, messages):
        system = ""
        out = []
        for m in messages:
            role = m.get("role")
            if role == "system":
                system += (m.get("content") or "") + "\n"
            elif role == "tool":
                out.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": m.get("tool_call_id"),
                     "content": m.get("content", "")}]})
            else:
                out.append({"role": role, "content": m.get("content") or ""})
        return system.strip(), out

    def chat(self, messages, tools=None, model=None, temperature=0.7) -> ChatResult:
        system, msgs = self._to_anthropic(messages)
        payload = {"model": model or self.model, "max_tokens": 2048,
                   "messages": msgs, "temperature": temperature}
        if system:
            payload["system"] = system
        if tools:
            payload["tools"] = [{"name": t["function"]["name"],
                                 "description": t["function"].get("description", ""),
                                 "input_schema": t["function"].get("parameters", {})}
                                for t in tools]
        req = urllib.request.Request(
            f"{self.base_url}/v1/messages", data=json.dumps(payload).encode(),
            headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01",
                     "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Anthropic HTTP {e.code}: {e.read().decode(errors='replace')[:200]}")
        text, tool_calls = "", []
        for block in data.get("content", []):
            if block.get("type") == "text":
                text += block.get("text", "")
            elif block.get("type") == "tool_use":
                tool_calls.append(ToolCall(id=block.get("id", ""), name=block.get("name", ""),
                                           arguments=block.get("input", {})))
        return ChatResult(text=text, tool_calls=tool_calls,
                          finish_reason="tool_calls" if tool_calls else "stop", raw=data)
