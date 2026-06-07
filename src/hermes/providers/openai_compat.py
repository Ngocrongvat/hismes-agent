"""Provider OpenAI-compatible: dùng được OpenAI, OpenRouter, hoặc endpoint local
(LM Studio / llama.cpp / vLLM) chỉ bằng cách đổi base_url.

Không phụ thuộc SDK: gọi REST trực tiếp qua urllib (stdlib) để giữ lõi zero-dep.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .base import LLMProvider, ChatResult, ToolCall


class OpenAICompatProvider(LLMProvider):
    name = "openai-compatible"

    def __init__(self, base_url: str, api_key: str | None, model: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    @property
    def available(self) -> bool:
        return bool(self.api_key) or "localhost" in self.base_url or "127.0.0.1" in self.base_url

    def chat(self, messages, tools=None, model=None, temperature=0.7) -> ChatResult:
        payload = {
            "model": model or self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools
        body = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        # OpenRouter khuyến nghị header định danh (không bắt buộc)
        headers.setdefault("HTTP-Referer", "https://github.com/")
        headers.setdefault("X-Title", "Hermes Agent")

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions", data=body, headers=headers
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            raise RuntimeError(f"LLM HTTP {e.code}: {detail}") from e

        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message", {})
        tool_calls = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function", {})
            args = fn.get("arguments") or "{}"
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            tool_calls.append(ToolCall(id=tc.get("id", ""), name=fn.get("name", ""), arguments=args))

        return ChatResult(
            text=msg.get("content") or "",
            tool_calls=tool_calls,
            finish_reason="tool_calls" if tool_calls else choice.get("finish_reason", "stop"),
            raw=data,
        )
