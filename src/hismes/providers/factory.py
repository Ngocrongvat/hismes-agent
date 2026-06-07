"""Chọn provider theo cấu hình; tự fallback Echo khi chưa có key."""

from __future__ import annotations

from .base import LLMProvider
from .echo import EchoProvider
from .openai_compat import OpenAICompatProvider
from .retry import RetryProvider


def build_provider(config) -> LLMProvider:
    """config: hismes.config.Config"""
    prov = OpenAICompatProvider(
        base_url=config.base_url, api_key=config.api_key, model=config.model
    )
    if not prov.available:
        return EchoProvider()
    # Bọc retry + rate-limit cho provider thật (chịu 429/5xx, giãn nhịp gọi).
    return RetryProvider(
        prov,
        max_retries=getattr(config, "max_retries", 3),
        min_interval=getattr(config, "min_interval", 0.0),
    )
