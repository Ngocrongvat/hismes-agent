# Hismes Agent

![CI](https://github.com/Ngocrongvat/hismes-agent/actions/workflows/ci.yml/badge.svg)

Self-improving AI agent framework — **learning loop**, **persistent memory**
(SQLite FTS5), **skills system** (91 skills, agentskills.io / `SKILL.md`), **multi-platform
gateway**, **cron scheduler**, và **MCP client**. Kiến trúc lấy cảm hứng từ
[Hermes Agent của NousResearch](https://github.com/NousResearch/hermes-agent);
đây là **bản hiện thực gốc, độc lập** (không dùng source của họ).

- **223 tools** (text/data/hash/math/web/media) + capability registries (web_search,
  image_gen, tts, transcription, browser_fetch) + execution backends (Local/SSH/Modal/Daytona).
- **Lõi zero-dependency** — chỉ stdlib Python 3.11+ (kể cả SQLite FTS5, HTTP, MCP).
- **Model-flexible** — bất kỳ endpoint OpenAI-compatible: OpenAI, OpenRouter, hoặc
  server local (LM Studio / llama.cpp / vLLM). Chưa có key vẫn chạy (EchoProvider offline).
- **Smart tool selection** — chỉ gửi tool liên quan cho LLM (mặc định ≤24/lượt trong 223) +
  meta-tool `search_capabilities` để khám phá thêm → tiết kiệm token; tương tự skills ≤15/prompt trong 91 skills.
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

Web chat **streaming token-by-token** qua SSE (`GET /api/chat/stream`): hiển thị
chữ chạy dần + tool-call real-time. Có ô **tìm trong hội thoại** (FTS5) và endpoint
**RAG ingest**. REST đầy đủ: `GET /api/stats|memories|skills|tools|search?q=`,
`POST /api/chat`, `POST /api/ingest {text, source}`.

## RAG — nạp tài liệu + semantic search

```python
from hismes.memory.ingest import Ingestor
Ingestor(agent.store).ingest_file("notes.md")     # chunk → memory
agent.chat("Tóm tắt nội dung notes")               # recall tự động khi cần
```

Retrieval **hybrid**: FTS5/BM25 (từ khóa) + **semantic vector** (cosine). Embeddings
mặc định là `HashingEmbedder` (offline, zero-dep, feature hashing); tự dùng endpoint
`/embeddings` khi có API key. Tool: `ingest_text`, `ingest_file`.

## Memory consolidation

```bash
PYTHONPATH=src python -m hismes.cli.main consolidate   # dedup + forget
```

Gộp memory gần trùng (cosine ≥ 0.92 nếu có vector, ngược lại so khớp chuẩn hóa) và
quên memory quá cũ — giữ lại tag bảo vệ (`skill`, `profile`, `pinned`). Tool:
`consolidate_memory`. Có thể lập lịch qua cron.

## Eval harness

```bash
PYTHONPATH=src python -m hismes.cli.main eval     # tỉ lệ đạt + thời gian mỗi case
```

Bộ test offline đo năng lực lõi (remember/recall, dùng tool, RAG). Mở rộng bằng
`EvalHarness([EvalCase(...)])`.

## Memory graph (liên kết tri thức)

```python
a = agent.store.remember("Hà Nội là thủ đô Việt Nam")
agent.tools.call("remember_linked", {"content": "Việt Nam ở Đông Nam Á"})  # tự liên kết
agent.tools.call("related_memories", {"memory_id": a})                       # memory liên quan
```

Memory mới tự liên kết với láng giềng ngữ nghĩa (cosine ≥ ngưỡng) tạo mạng lưới
liên tưởng. Tools: `remember_linked`, `related_memories`. Web có **đồ thị SVG trực
quan** (`GET /api/graph` → nodes/edges; panel "Memory graph" trên dashboard).

## Multi-step planner

```python
from hismes.agent.planner import Planner
pr = Planner(agent).execute("nghiên cứu thị trường và viết báo cáo sau đó gửi email")
print(pr.steps, pr.outputs)
```

Chia mục tiêu thành bước (LLM nếu có, heuristic nếu không) rồi thực thi tuần tự.
Tool `plan_and_execute` (có guard chống lồng).

Planner cũng **streaming** từng bước: `agent.planner.execute_stream(goal)` (generator
phát `plan`/`step_start`/`step_output`/`done`); web `GET /api/plan/stream` (SSE);
CLI `hismes plan "..."`.

## Multi-agent collaboration

```python
from hismes.agent.collab import AgentTeam
for c in AgentTeam(agent).collaborate("nên dùng SQL hay NoSQL?"):
    print(c.role, c.text)
```

Nhiều vai (Researcher → Critic → Synthesizer) đọc transcript chung và đóng góp lần
lượt qua nhiều vòng. Tool `collaborate`; CLI `hismes collab "..."`.

## Observability / tracing

Mỗi LLM/tool call được ghi span (tên, thời lượng, lỗi) vào ring buffer **và bền vững
ra `data/traces.jsonl`**. Xem qua `agent.tracer.recent()` / `load_persisted()`,
`agent.stats()["trace"]`, web `GET /api/traces`, hoặc CLI `hismes traces`.

## Rate-limit & retry

Provider thật được bọc `RetryProvider`: tự retry với backoff khi gặp 429/5xx/lỗi
mạng, và giãn nhịp tối thiểu giữa các lần gọi. Cấu hình qua `Config(max_retries=...,
min_interval=...)`.

## Plugin system

Thả file `.py` vào `plugins/` (hoặc `<data_dir>/plugins/`):

```python
from hismes.tools.registry import tool
@tool("reverse_text", "Đảo chuỗi", {"type":"object","properties":{"text":{"type":"string"}},"required":["text"]})
def reverse_text(text): return {"reversed": text[::-1]}
# hoặc: def register(registry, agent): registry.add(Tool(...))
```

Tự nạp lúc khởi động; thấy trong `agent.plugins`. Có sẵn `plugins/example_plugin.py`.

## Vận hành (health · sessions · usage)

```bash
PYTHONPATH=src python -m hismes.cli.main doctor     # chẩn đoán (exit 1 nếu có vấn đề)
PYTHONPATH=src python -m hismes.cli.main sessions   # liệt kê phiên hội thoại
PYTHONPATH=src python -m hismes.cli.main version
```

- `agent.health()` / web `GET /api/health`: provider, FTS5, data dir, đếm tool/skill/plugin/cron.
- `agent.store.sessions()` / web `GET /api/sessions`: phiên gần đây + số tin; `delete_session(id)`.
- `agent.usage` / `stats()["usage"]`: ước lượng llm_calls + prompt/completion tokens.
- `.env` (cwd) tự nạp vào môi trường (không ghi đè biến đã có).

## Web auth (multi-user)

```bash
HISMES_WEB_TOKEN=mysecret PYTHONPATH=src python -m hismes.cli.main web
```

Khi đặt token, mọi `/api/*` yêu cầu `Authorization: Bearer <token>` (hoặc `?token=`
cho EventSource); trang `/` mở để nhập token (lưu localStorage).

## Cron bền vững

```python
agent.add_cron("morning", 3600, "tóm tắt tin tức công nghệ")  # lưu data/cron.json
agent.scheduler.start()                                        # chạy nền
```

Job (dạng prompt) được ghi ra đĩa và **tự khôi phục** khi agent khởi động lại.

## Subagent — chạy song song nhiều workstream

Agent có tool `spawn_subagents` để chia một việc lớn thành nhiều nhiệm vụ con
chạy **song song** (ThreadPoolExecutor), mỗi subagent một session riêng. Có guard
chống đệ quy (subagent không spawn subagent).

```python
from hismes.agent.subagent import SubagentRunner
runner = SubagentRunner(agent, max_workers=4)
for r in runner.run_parallel(["nghiên cứu A", "tóm tắt B", "tính toán C"]):
    print(r.task, "→", r.output)
```

## Gateway đa nền tảng (Telegram · Discord · Slack · Signal · WhatsApp)

Đặt token cho kênh muốn dùng rồi chạy một lệnh — gateway tự bật mọi kênh có token:

```bash
export TELEGRAM_TOKEN=123:ABC          # @BotFather
export DISCORD_TOKEN=...                # Bot token (bật intent MESSAGE CONTENT)
export SLACK_APP_TOKEN=xapp-...         # Socket Mode app-level token
export SLACK_BOT_TOKEN=xoxb-...         # Bot token
PYTHONPATH=src python -m hismes.cli.main gateway
```

Hoặc bằng code:

```python
from hismes.gateway import Gateway, TelegramChannel, DiscordChannel, SlackChannel
gw = Gateway(agent)
gw.register(TelegramChannel(token="..."))
gw.register(DiscordChannel(token="..."))                      # Gateway WS + REST
gw.register(SlackChannel(app_token="xapp-", bot_token="xoxb-"))  # Socket Mode
gw.start()     # mỗi channel chạy trên thread riêng
```

- **Telegram**: Bot API long-polling.
- **Discord**: Gateway WebSocket (HELLO/IDENTIFY/heartbeat/MESSAGE_CREATE) + gửi qua REST.
- **Slack**: Socket Mode (apps.connections.open → WS, ack envelope) + chat.postMessage.
- **Signal**: signal-cli-rest-api (poll `/v1/receive`, gửi `/v2/send`).
- **WhatsApp**: Meta Cloud API — webhook nhận (verify + messages) + Graph API gửi.

Env tương ứng: `SIGNAL_BASE_URL`+`SIGNAL_NUMBER`, `WHATSAPP_PHONE_ID`+`WHATSAPP_TOKEN`
(+`WHATSAPP_VERIFY_TOKEN`).

Mỗi cuộc trò chuyện là một session riêng (`telegram:<chat_id>`, `discord:<channel>`,
`slack:<channel>`) → memory tách biệt. WebSocket client tự viết theo RFC 6455 (stdlib).

## Docker

```bash
docker compose up -d                          # web dashboard → :8800
docker compose --profile gateway up -d        # + gateway đa kênh
```

Cấu hình qua env (`HISMES_API_KEY`, `HISMES_MODEL`, `TELEGRAM_TOKEN`…). Dữ liệu
bền vững trong volume `hismes-data` (memory DB + skill học được).

## Kiến trúc

| Thành phần | Đường dẫn | Vai trò |
|---|---|---|
| Agent core | `src/hismes/agent/core.py` | Conversation loop + tool execution + memory |
| Providers | `src/hismes/providers/` | OpenAI-compatible (+SSE) + Echo + **Retry/rate-limit** wrapper |
| Collaboration | `src/hismes/agent/collab.py` | Nhiều vai (Researcher/Critic/Synthesizer) thảo luận |
| Memory | `src/hismes/memory/store.py` | SQLite FTS5 + **semantic vector** + **graph links** (per-thread conn, WAL) |
| Memory graph | `src/hismes/memory/graph.py` | Tự liên kết memory tương đồng; duyệt quan hệ |
| Planner | `src/hismes/agent/planner.py` | Chia mục tiêu → bước, thực thi tuần tự |
| Observability | `src/hismes/obs/tracer.py` | Tracing span cho LLM/tool call |
| Plugins | `src/hismes/agent/plugins.py` | Nạp tool từ thư mục ngoài (.py) |
| Embeddings | `src/hismes/memory/embeddings.py` | Hashing (offline) / OpenAI `/embeddings`; cosine |
| Consolidation | `src/hismes/memory/consolidate.py` | Dedup gần trùng + quên dần (giữ tag bảo vệ) |
| Eval | `src/hismes/eval/harness.py` | Bộ test đo chất lượng agent (offline) |
| Tools | `src/hismes/tools/` | Registry + builtin (file/shell/http/calc/memory) |
| Skills | `src/hismes/skills/` | SKILL.md loader + tự sinh skill (learning loop) |
| Agent subagent | `src/hismes/agent/subagent.py` | Spawn nhiều workstream song song (ThreadPool) |
| Gateway | `src/hismes/gateway/` | **Telegram·Discord·Slack·Signal·WhatsApp** (poll / WS / webhook) |
| Connectors | `src/hismes/connectors/ws.py` | WebSocket client RFC 6455 tự viết (stdlib socket+ssl) |
| Web | `src/hismes/web/server.py` | Dashboard stdlib http.server: SPA + REST + **SSE streaming** |
| RAG ingest | `src/hismes/memory/ingest.py` | Chunk tài liệu → memory; retrieval qua FTS5 |
| Scheduler | `src/hismes/scheduler/` | Cron job nền — **bền vững ra đĩa**, tự khôi phục |
| MCP | `src/hismes/mcp/` | Client (nạp tool ngoài) + **Server** (expose 223 tool qua stdio) |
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
PYTHONPATH=src python -m pytest tests/ -q     # 238 test, offline
```

## Tài liệu

- [Hướng dẫn sử dụng chi tiết](docs/GUIDE.md) — **có phần "Dành cho người mới bắt đầu"** + thuật ngữ giải thích đơn giản, rồi 16 phần chuyên sâu (cài đặt, cấu hình, CLI, API, bộ nhớ/RAG, tools/skills, MCP, gateway, web, triển khai, sự cố).
- [So sánh & chấm điểm vs Hermes](docs/COMPARISON.md)
- [CHANGELOG](CHANGELOG.md)

## Giấy phép

MIT.
