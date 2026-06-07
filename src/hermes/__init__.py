"""Hermes Agent — self-improving AI agent framework.

Kiến trúc bám sát Hermes Agent (NousResearch): agent loop + tool execution,
persistent memory (SQLite FTS5), skills system (agentskills.io / SKILL.md),
multi-platform gateway, cron scheduler, MCP client, model-flexible providers.

Bản hiện thực gốc, zero hard-dependency (lõi chỉ stdlib); cài extras `llm`
để dùng model thật qua OpenAI-compatible endpoint (OpenAI/OpenRouter/local).
"""

__version__ = "0.1.0"
