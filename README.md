# Hermes Agent

Self-improving AI agent framework — **learning loop**, **persistent memory**
(SQLite FTS5), **skills system** (agentskills.io / `SKILL.md`), **multi-platform
gateway**, **cron scheduler**, và **MCP client**. Kiến trúc bám sát
[Hermes Agent của NousResearch](https://github.com/NousResearch/hermes-agent);
đây là **bản hiện thực gốc, độc lập** (không dùng source của họ).

- **Lõi zero-dependency** — chỉ stdlib Python 3.11+ (kể cả SQLite FTS5, HTTP, MCP).
- **Model-flexible** — bất kỳ endpoint OpenAI-compatible: OpenAI, OpenRouter, hoặc
  server local (LM Studio / llama.cpp / vLLM). Chưa có key vẫn chạy (EchoProvider offline).
- **An toàn** — tool nguy hiểm (shell/http/write) phải xin phép; API key chỉ ở RAM.

## Cài đặt & chạy

```bash
# Với uv (khuyến nghị)
uv sync
uv run hermes                       # REPL tương tác

# Hoặc chạy trực tiếp (không cài)
PYTHONPATH=src python -m hermes.cli.main          # REPL
PYTHONPATH=src python -m hermes.cli.main chat "2+2 bằng mấy?"
PYTHONPATH=src python -m hermes.cli.main stats
```

Cấu hình LLM qua biến môi trường:

```bash
export HERMES_BASE_URL=https://openrouter.ai/api/v1   # hoặc OpenAI / local
export HERMES_MODEL=anthropic/claude-3.5-sonnet
export HERMES_API_KEY=sk-...                           # hoặc OPENROUTER_API_KEY / OPENAI_API_KEY
```

Chạy model local (offline hoàn toàn):

```bash
export HERMES_BASE_URL=http://localhost:1234/v1       # LM Studio / llama.cpp / vLLM
export HERMES_MODEL=local-model
```

## Kiến trúc

| Thành phần | Đường dẫn | Vai trò |
|---|---|---|
| Agent core | `src/hermes/agent/core.py` | Conversation loop + tool execution + memory |
| Providers | `src/hermes/providers/` | OpenAI-compatible + Echo fallback (model-flexible) |
| Memory | `src/hermes/memory/store.py` | SQLite FTS5: memories, session search, user profile |
| Tools | `src/hermes/tools/` | Registry + builtin (file/shell/http/calc/memory) |
| Skills | `src/hermes/skills/` | SKILL.md loader + tự sinh skill (learning loop) |
| Gateway | `src/hermes/gateway/` | Khung đa nền tảng (Telegram/Discord/Slack/CLI) |
| Scheduler | `src/hermes/scheduler/` | Cron job nền |
| MCP | `src/hermes/mcp/` | Client stdio JSON-RPC, nạp tool ngoài |
| CLI | `src/hermes/cli/main.py` | REPL + slash command |

## Sử dụng bằng code

```python
from hermes.config import Config
from hermes.agent.core import Agent

agent = Agent(config=Config(model="anthropic/claude-3.5-sonnet"))
print(agent.chat("Ghi nhớ: tôi thích Python", session="demo"))
print(agent.chat("Tôi thích ngôn ngữ nào?", session="demo"))   # recall từ memory

# Learning loop — tự sinh skill
agent.learn_skill("deploy", "Triển khai app", "1. test\n2. build\n3. ship")
print(agent.stats())
```

## Kiểm thử

```bash
PYTHONPATH=src python -m pytest tests/ -q     # 11 test, offline
```

## Giấy phép

MIT.
