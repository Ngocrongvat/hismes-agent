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
        headers.setdefault("X-Title", "Hismes Agent")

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

    def stream(self, messages, tools=None, model=None, temperature=0.7):
        """Streaming SSE: phát từng delta text, gộp dần tool_call deltas."""
        payload = {
            "model": model or self.model, "messages": messages,
            "temperature": temperature, "stream": True,
        }
        if tools:
            payload["tools"] = tools
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode(), headers=headers,
        )
        text_parts: list[str] = []
        tool_acc: dict[int, dict] = {}   # index → {id, name, args(str)}
        finish = "stop"
        try:
            resp = urllib.request.urlopen(req, timeout=120)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            raise RuntimeError(f"LLM HTTP {e.code}: {detail}") from e
        with resp:
            for raw in resp:
                line = raw.decode(errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue
                choice = (chunk.get("choices") or [{}])[0]
                delta = choice.get("delta", {})
                if delta.get("content"):
                    text_parts.append(delta["content"])
                    yield ("text", delta["content"])
                for tc in delta.get("tool_calls") or []:
                    idx = tc.get("index", 0)
                    slot = tool_acc.setdefault(idx, {"id": "", "name": "", "args": ""})
                    if tc.get("id"):
                        slot["id"] = tc["id"]
                    fn = tc.get("function", {})
                    if fn.get("name"):
                        slot["name"] = fn["name"]
                    if fn.get("arguments"):
                        slot["args"] += fn["arguments"]
                if choice.get("finish_reason"):
                    finish = choice["finish_reason"]

        tool_calls = []
        for idx in sorted(tool_acc):
            slot = tool_acc[idx]
            try:
                args = json.loads(slot["args"] or "{}")
            except json.JSONDecodeError:
                args = {}
            tool_calls.append(ToolCall(id=slot["id"] or f"call_{idx}",
                                       name=slot["name"], arguments=args))
        result = ChatResult(
            text="".join(text_parts), tool_calls=tool_calls,
            finish_reason="tool_calls" if tool_calls else finish,
        )
        yield ("result", result)
