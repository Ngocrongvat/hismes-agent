"""Chọn provider theo cấu hình; tự fallback Echo khi chưa có key."""

from __future__ import annotations

from .base import LLMProvider
from .echo import EchoProvider
from .openai_compat import OpenAICompatProvider


def build_provider(config) -> LLMProvider:
    """config: hermes.config.Config"""
    prov = OpenAICompatProvider(
        base_url=config.base_url, api_key=config.api_key, model=config.model
    )
    if prov.available:
        return prov
    return EchoProvider()
