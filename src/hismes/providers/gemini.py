"""Google Gemini adapter (Generative Language API) — bổ sung adapter native.

urllib (zero-dep). Chuẩn hóa response về ChatResult chung (text + tool_calls).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .base import LLMProvider, ChatResult, ToolCall

BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-1.5-flash"):
        self.api_key = api_key
        self.model = model

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def _to_contents(self, messages):
        system = ""
        contents = []
        for m in messages:
            role = m.get("role")
            if role == "system":
                system += (m.get("content") or "") + "\n"
            elif role == "tool":
                contents.append({"role": "function", "parts": [
                    {"functionResponse": {"name": m.get("name", "tool"),
                                          "response": {"content": m.get("content", "")}}}]})
            else:
                g_role = "model" if role == "assistant" else "user"
                contents.append({"role": g_role, "parts": [{"text": m.get("content") or ""}]})
        return system.strip(), contents

    def chat(self, messages, tools=None, model=None, temperature=0.7) -> ChatResult:
        system, contents = self._to_contents(messages)
        payload = {"contents": contents,
                   "generationConfig": {"temperature": temperature}}
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        if tools:
            payload["tools"] = [{"functionDeclarations": [
                {"name": t["function"]["name"],
                 "description": t["function"].get("description", ""),
                 "parameters": t["function"].get("parameters", {})}
                for t in tools]}]
        mdl = model or self.model
        url = f"{BASE}/models/{mdl}:generateContent?key={self.api_key}"
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Gemini HTTP {e.code}: {e.read().decode(errors='replace')[:200]}")
        text, tool_calls = "", []
        cands = data.get("candidates", [])
        if cands:
            for i, part in enumerate(cands[0].get("content", {}).get("parts", [])):
                if "text" in part:
                    text += part["text"]
                elif "functionCall" in part:
                    fc = part["functionCall"]
                    tool_calls.append(ToolCall(id=f"call_{i}", name=fc.get("name", ""),
                                               arguments=fc.get("args", {}) or {}))
        return ChatResult(text=text, tool_calls=tool_calls,
                          finish_reason="tool_calls" if tool_calls else "stop", raw=data)
