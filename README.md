# Hismes Agent

Self-improving AI agent framework — **learning loop**, **persistent memory**
(SQLite FTS5), **skills system** (agentskills.io / `SKILL.md`), **multi-platform
gateway**, **cron scheduler**, và **MCP client**. Kiến trúc lấy cảm hứng từ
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
uv run hismes                       # REPL tương tác

# Hoặc chạy trực tiếp (không cài)
PYTHONPATH=src python -m hismes.cli.main          # REPL
PYTHONPATH=src python -m hismes.cli.main chat "2+2 bằng mấy?"
PYTHONPATH=src python -m hismes.cli.main stats
```

Cấu hình LLM qua biến môi trường:

```bash
export HISMES_BASE_URL=https://openrouter.ai/api/v1   # hoặc OpenAI / local
export HISMES_MODEL=anthropic/claude-3.5-sonnet
export HISMES_API_KEY=sk-...                           # hoặc OPENROUTER_API_KEY / OPENAI_API_KEY
```

Chạy model local (offline hoàn toàn):

```bash
export HISMES_BASE_URL=http://localhost:1234/v1       # LM Studio / llama.cpp / vLLM
export HISMES_MODEL=local-model
```

## Web Dashboard

```bash
PYTHONPATH=src python -m hismes.cli.main web          # → http://127.0.0.1:8800
PYTHONPATH=src python -m hismes.cli.main web 9000     # cổng tùy chọn
```

SPA vanilla JS: chat streaming tool-call, bảng thống kê, skills, tools. REST API:
`GET /api/stats|memories|skills|tools`, `POST /api/chat {message, session}`.

## Gateway Telegram

```bash
export TELEGRAM_TOKEN=123456:ABC...      # token từ @BotFather
PYTHONPATH=src python -m hismes.cli.main gateway
```

Hoặc bằng code:

```python
from hismes.gateway import Gateway, TelegramChannel
gw = Gateway(agent)
gw.register(TelegramChannel(token="..."))
gw.start()     # mỗi channel long-poll trên thread riêng
```

Mỗi người dùng Telegram là một session riêng (`telegram:<chat_id>`) — memory tách biệt.

## Kiến trúc

| Thành phần | Đường dẫn | Vai trò |
|---|---|---|
| Agent core | `src/hismes/agent/core.py` | Conversation loop + tool execution + memory |
| Providers | `src/hismes/providers/` | OpenAI-compatible + Echo fallback (model-flexible) |
| Memory | `src/hismes/memory/store.py` | SQLite FTS5: memories, session search, user profile |
| Tools | `src/hismes/tools/` | Registry + builtin (file/shell/http/calc/memory) |
| Skills | `src/hismes/skills/` | SKILL.md loader + tự sinh skill (learning loop) |
| Gateway | `src/hismes/gateway/` | Đa nền tảng — **Telegram adapter thật** (long-poll) + khung Channel |
| Web | `src/hismes/web/server.py` | Dashboard stdlib http.server: SPA + REST API + chat |
| Scheduler | `src/hismes/scheduler/` | Cron job nền |
| MCP | `src/hismes/mcp/` | Client stdio JSON-RPC, nạp tool ngoài |
| CLI | `src/hismes/cli/main.py` | REPL + slash command |

## Sử dụng bằng code

```python
from hismes.config import Config
from hismes.agent.core import Agent

agent = Agent(config=Config(model="anthropic/claude-3.5-sonnet"))
print(agent.chat("Ghi nhớ: tôi thích Python", session="demo"))
print(agent.chat("Tôi thích ngôn ngữ nào?", session="demo"))   # recall từ memory

# Learning loop — tự sinh skill
agent.learn_skill("deploy", "Triển khai app", "1. test\n2. build\n3. ship")
print(agent.stats())
```

## Kiểm thử

```bash
PYTHONPATH=src python -m pytest tests/ -q     # 19 test, offline
```

## Giấy phép

MIT.
