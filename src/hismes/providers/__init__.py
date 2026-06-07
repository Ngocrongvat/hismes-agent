"""LLM providers — model-flexible, OpenAI-compatible first."""

from .base import LLMProvider, ChatResult, ToolCall
from .openai_compat import OpenAICompatProvider
from .echo import EchoProvider
from .factory import build_provider

__all__ = [
    "LLMProvider", "ChatResult", "ToolCall",
    "OpenAICompatProvider", "EchoProvider", "build_provider",
]
