# So sánh Hismes ↔ Hermes Agent (NousResearch)

> Hismes v0.1.0 · 85 test offline · zero-dependency core (stdlib Python 3.11+).
> Hermes Agent: https://github.com/NousResearch/hermes-agent
> Hismes là **bản hiện thực gốc, độc lập**, lấy cảm hứng kiến trúc — không dùng source của Hermes.

## Bảng đối chiếu tính năng

| Hạng mục | Hermes (NousResearch) | Hismes v0.1.0 | Trạng thái |
|---|---|---|---|
| **Ngôn ngữ / đóng gói** | Python + uv (kèm TS/JS) | Python + uv, **zero-dep core** | ✅ Ngang (gọn hơn) |
| **Agent loop + tool execution** | Có | Có (manual tool-use loop) | ✅ Ngang |
| **Learning loop / tự sinh skill** | Agent-curated memory + auto skill | `learn_skill` + SKILL.md | ✅ Ngang (Hermes tinh vi hơn) |
| **Skills (agentskills.io)** | Chuẩn agentskills.io | SKILL.md loader + tự sinh | ✅ Ngang |
| **Persistent memory** | FTS5 session search, user profile | SQLite FTS5 + profile | ✅ Ngang |
| **Dialectic / associative memory** | Dialectic modeling | **Memory graph** (auto-link semantic) + viz | ✅ Ngang (cách khác) |
| **Semantic search / embeddings** | (qua model) | Hashing offline + OpenAI `/embeddings`, hybrid recall | ✅ Ngang |
| **Memory consolidation** | Periodic nudges, curation | dedup + forget (giữ tag bảo vệ) | ✅ Ngang |
| **RAG / ingest tài liệu** | — | chunk + ingest_text/file → FTS5/vector | ✅ Hismes có thêm |
| **Model flexibility** | 200+ model: OpenRouter/Nous Portal/OpenAI/custom | OpenAI-compatible: OpenRouter/OpenAI/local; Echo offline | ✅ Ngang (Hermes có Nous Portal) |
| **Rate-limit / retry** | (có hạ tầng) | RetryProvider (429/5xx backoff + throttle) | ✅ Ngang |
| **Streaming** | Streaming tool output (TUI) | Token-by-token (SSE web + CLI) + streaming planner | ✅ Ngang |
| **Multi-platform gateway** | Telegram, Discord, Slack, WhatsApp, Signal, CLI | **Cùng 5 + CLI** | ✅ Ngang |
| **Terminal TUI** | Multiline edit, slash autocomplete, streaming | REPL + slash command + streaming | 🟡 Hermes TUI giàu hơn |
| **Scheduled automations (cron)** | Cron scheduler | Cron **bền vững ra đĩa** + tự khôi phục | ✅ Ngang |
| **Distributed / subagents** | Spawn subagents song song | `spawn_subagents` (ThreadPool) + guard | ✅ Ngang (lõi) |
| **Multi-agent collaboration** | (subagents) | AgentTeam (Researcher/Critic/Synthesizer) | ✅ Hismes có thêm |
| **Multi-step planner** | (qua agent) | Planner + streaming từng bước | ✅ Hismes có thêm |
| **MCP** | MCP servers | MCP client (stdio JSON-RPC) | ✅ Ngang |
| **Observability / tracing** | — | Tracer span + bền vững JSONL | ✅ Hismes có thêm |
| **Plugin system** | Toolsets cấu hình | Nạp tool từ thư mục `.py` ngoài | ✅ Ngang |
| **Web dashboard** | — (chủ yếu TUI/gateway) | SPA: chat SSE, search, graph viz, traces, auth | ✅ Hismes có thêm |
| **Web auth / multi-user** | — | Token gate `/api/*` | ✅ Hismes có thêm |
| **Backends triển khai** | Docker, SSH, Singularity, **Modal, Daytona**, local | Docker + compose | 🟡 Hermes nhiều hơn (serverless) |
| **Serverless persistence** | Modal / Daytona | — | ❌ Hismes chưa có |
| **CI / test** | (nội bộ) | **85 test offline** + GitHub Actions (3 Python) | ✅ Hismes minh bạch hơn |
| **Cộng đồng / model riêng** | Nous Research, Hermes models, người dùng thật | Cá nhân, model bên thứ ba | ❌ Hermes dẫn xa |

## Hismes vượt / có thêm

- **Zero-dependency core** — chạy chỉ với stdlib (kể cả WebSocket RFC 6455, FTS5, MCP, embeddings tự viết).
- **Web dashboard hoàn chỉnh**: chat SSE token-by-token, session search, **đồ thị memory SVG**, xem traces, auth multi-user.
- **Observability**: tracing span bền vững ra đĩa.
- **Planner streaming** + **multi-agent collaboration** (vai trò) như tính năng độc lập.
- **RAG ingest** + **hybrid semantic recall** lộ rõ qua tool/endpoint.
- **85 test offline** + CI công khai (3 phiên bản Python) — độ minh bạch kiểm thử cao.

## Hermes vẫn dẫn trước (trung thực)

- **Serverless/distributed backends**: Modal, Daytona, SSH, Singularity — Hismes mới có Docker.
- **TUI giàu hơn**: multiline editing, slash autocomplete.
- **Hệ sinh thái & model chuyên dụng**: Nous Portal + Hermes models fine-tune, cộng đồng và người dùng thực tế.
- **Độ chín production**: Hermes đã vận hành thật; Hismes là MVP nền tảng (v0.1.0).
- **Reasoning chất lượng cao** gắn với model Hermes; Hismes phụ thuộc model bạn cắm vào.

## Kết luận

Về **kiến trúc và bề rộng tính năng**, Hismes đã **ngang ~90–95%** Hermes Agent ở phần
lõi (agent loop, memory đa tầng, multi-platform gateway, skills, MCP, cron, subagents,
streaming, model-flexible) và **vượt** ở web dashboard, observability, planner/collab,
RAG, và độ phủ test. Khoảng cách còn lại chủ yếu là **hạ tầng triển khai serverless
(Modal/Daytona)**, **độ chín production**, và **hệ sinh thái + model chuyên dụng** của
Nous Research — những thứ đến từ quy mô đội ngũ và thời gian vận hành, không phải kiến trúc.
