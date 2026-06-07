"""Model metadata registry — danh mục model (giống model_metadata của Hermes).

Liệt kê model phổ biến theo nhà cung cấp cho UI/picker. Có thể nạp động từ
endpoint OpenRouter (/models) khi có mạng. Dùng để gợi ý, không bắt buộc.
"""

from __future__ import annotations

import json
import urllib.request

# Danh mục tĩnh (đại diện; OpenRouter có 200+ qua fetch_openrouter_models)
KNOWN_MODELS = {
    "anthropic": [
        "claude-opus-4-20250514", "claude-3-5-sonnet-20241022",
        "claude-3-5-haiku-20241022", "claude-3-opus-20240229",
    ],
    "openai": ["gpt-4o", "gpt-4o-mini", "o1", "o1-mini", "gpt-4-turbo", "gpt-3.5-turbo"],
    "google": ["gemini-1.5-pro", "gemini-1.5-flash", "gemini-2.0-flash-exp"],
    "meta": ["llama-3.3-70b", "llama-3.1-405b", "llama-3.1-8b"],
    "mistral": ["mistral-large", "mistral-small", "mixtral-8x7b", "codestral"],
    "deepseek": ["deepseek-chat", "deepseek-r1", "deepseek-coder"],
    "qwen": ["qwen-2.5-72b", "qwen-2.5-coder-32b", "qwq-32b"],
    "nous": ["hermes-3-llama-3.1-405b", "hermes-3-llama-3.1-70b", "hermes-2-pro"],
    "local": ["local-model", "llama3.1", "qwen2.5", "mistral", "phi3"],
}


def all_models() -> list[str]:
    out = []
    for provider, models in KNOWN_MODELS.items():
        for m in models:
            out.append(f"{provider}/{m}")
    return out


def fetch_openrouter_models(timeout: float = 10) -> list[str]:
    """Nạp danh sách model thật từ OpenRouter (200+). Trả [] nếu lỗi mạng."""
    try:
        with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=timeout) as r:
            data = json.loads(r.read().decode())
        return [m.get("id") for m in data.get("data", []) if m.get("id")]
    except Exception:
        return []


def find_models(query: str) -> list[str]:
    q = (query or "").lower()
    return [m for m in all_models() if q in m.lower()]
