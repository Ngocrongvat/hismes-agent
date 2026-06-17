# Hướng dẫn sử dụng chi tiết — Hismes Agent

> **Mới dùng lần đầu?** Bỏ qua các con số kỹ thuật bên dưới và đọc thẳng phần
> [**0. Dành cho người mới bắt đầu**](#0-dành-cho-người-mới-bắt-đầu) — có hướng dẫn
> từng bước và bảng [thuật ngữ](#thuật-ngữ-giải-thích-đơn-giản). Các phần 1–16 dành
> cho khi bạn muốn đi sâu.

> Hismes Agent v0.2.0 · 223 tools · 91 skills · 238 test offline · zero-dependency core (stdlib Python 3.11+).
> Kiến trúc lấy cảm hứng từ [Hermes Agent (NousResearch)](https://github.com/NousResearch/hermes-agent);
> bản hiện thực gốc, độc lập, MIT.

## Mục lục
- [Dành cho người mới bắt đầu](#0-dành-cho-người-mới-bắt-đầu) ← **bắt đầu ở đây**
- [Thuật ngữ (giải thích đơn giản)](#thuật-ngữ-giải-thích-đơn-giản)
1. [Cài đặt](#1-cài-đặt)
2. [Cấu hình LLM](#2-cấu-hình-llm)
3. [Các chế độ chạy (CLI)](#3-các-chế-độ-chạy-cli)
4. [Dùng bằng code (Python API)](#4-dùng-bằng-code-python-api)
5. [Bộ nhớ: memory, RAG, graph, consolidation](#5-bộ-nhớ)
6. [Tools (223) & smart selection](#6-tools)
7. [Skills (91)](#7-skills)
8. [Planner, subagents, multi-agent](#8-planner-subagents-multi-agent)
9. [MCP: client & server](#9-mcp-client--server)
10. [Gateway đa nền tảng](#10-gateway-đa-nền-tảng)
11. [Web dashboard & REST API](#11-web-dashboard--rest-api)
12. [Cron, plugins, secrets](#12-cron-plugins-secrets)
13. [Observability & vận hành](#13-observability--vận-hành)
14. [Triển khai (Docker)](#14-triển-khai-docker)
15. [Cấu hình (Config) đầy đủ](#15-cấu-hình-config-đầy-đủ)
16. [Khắc phục sự cố](#16-khắc-phục-sự-cố)

---

## 0. Dành cho người mới bắt đầu

### Hismes là gì? (giải thích trong 30 giây)
Hismes là một **trợ lý AI** chạy trên máy bạn. Bạn nhắn cho nó bằng tiếng Việt/Anh,
nó **trả lời** và có thể **tự dùng công cụ** (tính toán, đọc file, tìm web…), **nhớ**
những gì bạn nói, và làm theo các **quy trình mẫu** có sẵn. Nó không lưu mật khẩu/khóa
ra đĩa và hỏi phép trước khi làm việc nguy hiểm.

> Bạn **không cần** đăng ký gì để thử: chạy được ngay ở chế độ offline (sẽ trả lời
> đơn giản kiểu "tiếng vọng"). Muốn nó **thông minh thật** thì cắm một "khóa API" (xem Bước 3).

### Bạn cần chuẩn bị gì?
1. **Python 3.11 trở lên**. Kiểm tra bằng cách mở Terminal/CMD và gõ:
   ```bash
   python --version
   ```
   Nếu báo lỗi hoặc thấp hơn 3.11, tải tại https://www.python.org/downloads/ rồi cài.
2. **Tải mã nguồn Hismes** về một thư mục (giải nén hoặc `git clone`).

### Bước 1 — Mở thư mục dự án trong Terminal
```bash
cd đường/dẫn/tới/hismes-agent
```
(Windows: mở thư mục trong File Explorer, gõ `cmd` vào thanh địa chỉ rồi Enter.)

### Bước 2 — Chạy thử lần đầu (không cần cài gì)
```bash
# Windows
set PYTHONPATH=src && python -m hismes.cli.main

# macOS / Linux
PYTHONPATH=src python -m hismes.cli.main
```
Bạn sẽ thấy dấu nhắc `You>`. Gõ thử:
```
You> tính giúp 12 * 8 + 5
```
Lúc này (chưa có khóa API) nó chạy chế độ offline nên trả lời đơn giản — **bình thường**.
Gõ `/exit` để thoát.

### Bước 3 — Cho Hismes "bộ não" thật (tùy chọn nhưng nên làm)
Hismes cần một **mô hình ngôn ngữ (LLM)** để trả lời thông minh. Bạn lấy một **khóa API**
từ một nhà cung cấp, ví dụ [OpenRouter](https://openrouter.ai) (hỗ trợ rất nhiều model).
Tạo file tên `.env` trong thư mục dự án với nội dung:
```
HISMES_BASE_URL=https://openrouter.ai/api/v1
HISMES_MODEL=anthropic/claude-3.5-sonnet
HISMES_API_KEY=sk-...   ← dán khóa của bạn vào đây
```
Hismes **tự đọc file `.env`** khi khởi động. Chạy lại Bước 2 — giờ nó trả lời thật sự.

> 💡 Không có khóa? Bạn vẫn dùng được mọi **công cụ** (máy tính, đổi đơn vị, mã hóa…)
> vì chúng chạy hoàn toàn trên máy. Chỉ phần "trò chuyện thông minh" mới cần khóa.

### Bước 4 — Thử giao diện web (dễ dùng hơn dòng lệnh)
```bash
PYTHONPATH=src python -m hismes.cli.main web
```
Mở trình duyệt vào **http://127.0.0.1:8800** — có ô chat, xem skills/tools, đồ thị bộ nhớ.

### Bạn có thể nhờ Hismes làm gì? (ví dụ gõ thẳng)
- "Ghi nhớ: tôi tên Ngọc, thích Python" → rồi sau hỏi "tôi tên gì?"
- "Đổi 5 km sang dặm" · "mã hóa base64 chuỗi xin chào"
- "tính tiền trả góp 100 triệu, 12%/năm, 12 tháng"
- "lập kế hoạch ra mắt một website" (nó sẽ chia thành các bước)

### 3 điều nên biết về an toàn
1. **Khóa API chỉ nằm trong bộ nhớ tạm**, không bị ghi ra file cấu hình.
2. Các việc **nguy hiểm** (chạy lệnh hệ thống, xóa/ghi file, gọi mạng) sẽ **hỏi phép** trước.
3. Khi mở web ra Internet, hãy bật mật khẩu: đặt biến `HISMES_WEB_TOKEN=...`.

### Gặp trục trặc?
Chạy lệnh chẩn đoán — nó nói cho bạn biết thiếu gì:
```bash
PYTHONPATH=src python -m hismes.cli.main doctor
```
Xem thêm bảng [Khắc phục sự cố](#16-khắc-phục-sự-cố) ở cuối.

---

## Thuật ngữ (giải thích đơn giản)

| Thuật ngữ | Nghĩa dễ hiểu |
|---|---|
| **Agent** | "Trợ lý AI" — thứ bạn đang trò chuyện và nhờ việc |
| **LLM** | Mô hình ngôn ngữ lớn — "bộ não" giúp agent hiểu và trả lời |
| **API key (khóa API)** | Mã bí mật để dùng LLM của nhà cung cấp (như "vé vào cửa") |
| **Provider** | Nhà cung cấp LLM (OpenAI, OpenRouter, Anthropic, Google Gemini…) |
| **Tool (công cụ)** | Một việc cụ thể agent tự làm được: tính toán, đọc file, tìm web… |
| **Skill (kỹ năng)** | Một **quy trình mẫu** gồm các bước cho việc hay gặp (vd "viết test") |
| **Session (phiên)** | Một cuộc trò chuyện riêng; mỗi phiên có bộ nhớ riêng |
| **Memory (bộ nhớ)** | Nơi agent lưu thông tin để nhớ lâu dài giữa các lần chat |
| **RAG** | Cho agent "đọc" tài liệu của bạn rồi trả lời dựa trên đó |
| **MCP** | Chuẩn để các agent/công cụ kết nối, chia sẻ tool cho nhau |
| **Gateway** | Cầu nối để agent nhận/trả tin qua Telegram, Discord, Slack… |
| **CLI** | Giao diện dòng lệnh (gõ lệnh trong Terminal) |
| **REPL** | Chế độ trò chuyện tương tác: gõ — nhận trả lời — gõ tiếp |
| **Token** | Đơn vị văn bản LLM xử lý; càng nhiều token càng tốn chi phí |
| **`.env`** | File chứa cấu hình/khóa, đặt ở thư mục dự án, agent tự đọc |

---

## 1. Cài đặt

Yêu cầu: **Python 3.11+**. Lõi không cần thư viện ngoài.

```bash
git clone <repo-url> hismes-agent && cd hismes-agent

# Cách A — uv (khuyến nghị)
uv sync
uv run hismes                       # REPL

# Cách B — chạy trực tiếp, không cài
PYTHONPATH=src python -m hismes.cli.main

# Cách C — cài như package
pip install .                       # rồi: hismes
```

Tùy chọn (chỉ khi cần): `pip install openai` để dùng SDK; lõi vẫn gọi REST bằng `urllib` nên không bắt buộc.

Xác nhận: `PYTHONPATH=src python -m pytest tests/ -q` → **238 passed**.

---

## 2. Cấu hình LLM

Model-flexible: bất kỳ endpoint **OpenAI-compatible** (OpenAI/OpenRouter/local) + **Anthropic** + **Gemini**. Không có key vẫn chạy bằng **EchoProvider** (offline, để thử luồng).

### Qua biến môi trường (hoặc file `.env` ở thư mục hiện tại — tự nạp)
```bash
export HISMES_BASE_URL=https://openrouter.ai/api/v1
export HISMES_MODEL=anthropic/claude-3.5-sonnet
export HISMES_API_KEY=sk-...        # hoặc OPENROUTER_API_KEY / OPENAI_API_KEY
```

### Chạy model local (offline hoàn toàn)
```bash
export HISMES_BASE_URL=http://localhost:1234/v1   # LM Studio / llama.cpp / vLLM
export HISMES_MODEL=local-model
```

### Bằng code (chọn provider native)
```python
from hismes.config import Config
from hismes.agent.core import Agent

# OpenAI-compatible (mặc định)
agent = Agent(config=Config(api_key="sk-...", model="gpt-4o"))

# Anthropic native
agent = Agent(config=Config(provider="anthropic", api_key="sk-ant-...",
                            model="claude-3-5-sonnet-20241022"))

# Gemini native
agent = Agent(config=Config(provider="gemini", api_key="...",
                            model="gemini-1.5-flash"))
```

> 🔒 API key chỉ giữ trong RAM, **không bao giờ ghi ra `config.json`**.
> Provider thật được bọc `RetryProvider`: tự retry backoff khi 429/5xx, rate-limit tùy chọn.

---

## 3. Các chế độ chạy (CLI)

```bash
hismes                      # REPL (Tab gợi ý, kết dòng \ để nhập nhiều dòng)
hismes chat "2+2 bằng mấy?" # một lượt rồi thoát
hismes web [port]           # Web dashboard (mặc định :8800)
hismes gateway              # Gateway đa kênh (theo token trong env)
hismes mcp-server           # Chạy như MCP server (stdio JSON-RPC)
hismes plan "mục tiêu..."   # Lập kế hoạch + thực thi, in từng bước
hismes collab "nhiệm vụ"    # Nhiều vai thảo luận
hismes eval                 # Bộ eval đo chất lượng (exit 1 nếu fail)
hismes consolidate          # Dọn bộ nhớ (dedup + forget)
hismes stats | doctor       # Thống kê | chẩn đoán hệ thống
hismes sessions | traces    # Liệt kê phiên | xem span đã ghi
hismes version | skills | config
```

(Chạy trực tiếp: thay `hismes` bằng `PYTHONPATH=src python -m hismes.cli.main`.)

---

## 4. Dùng bằng code (Python API)

```python
from hismes.config import Config
from hismes.agent.core import Agent

agent = Agent(config=Config(data_dir="data"))

# Hội thoại có nhớ ngữ cảnh theo session
agent.chat("Ghi nhớ: tôi thích Python", session="demo")
print(agent.chat("Tôi thích ngôn ngữ nào?", session="demo"))   # recall tự động

# Streaming token-by-token
for tok in agent.chat_stream("Kể một câu chuyện ngắn", session="demo"):
    print(tok, end="", flush=True)

# Theo dõi sự kiện (tool calls) qua callback
def on_event(e):
    print(e.kind, e.data)
agent.chat("tính 12 * 9", session="demo", on_event=on_event)

# Học skill mới (learning loop)
agent.learn_skill("deploy", "Triển khai app", "1. test\n2. build\n3. ship")

print(agent.stats())      # provider, tools, skills, memory, usage, trace...
print(agent.health())     # chẩn đoán
agent.close()
```

---

## 5. Bộ nhớ

```python
# Memory cơ bản (FTS5 full-text + semantic vector → hybrid)
agent.store.remember("LangChain là framework LLM", tags="llm")
hits = agent.store.hybrid_recall("framework cho mô hình ngôn ngữ")

# RAG: nạp tài liệu → chunk vào memory, recall khi cần
from hismes.memory.ingest import Ingestor
Ingestor(agent.store).ingest_file("notes.md")
agent.chat("Tóm tắt notes")                  # tự recall

# Memory graph: tự liên kết tri thức
agent.tools.call("remember_linked", {"content": "Python phổ biến cho AI"})
agent.tools.call("related_memories", {"memory_id": 1})

# Consolidation: gộp trùng + quên cũ (giữ tag skill/profile/pinned)
agent.tools.call("consolidate_memory", {"max_age_days": 90})

# Session: lịch sử dài tự nén (giữ lượt đầu + tóm tắt giữa + gần nhất)
agent.store.sessions()                       # liệt kê phiên
agent.store.delete_session("demo")
```

Embeddings: `HashingEmbedder` (offline, zero-dep) mặc định; tự dùng endpoint `/embeddings` khi có API key.

---

## 6. Tools

**223 tools** trong 16 pack. Mỗi lượt chat chỉ gửi **≤24 tool liên quan** cho LLM (smart selection) + meta-tool `search_capabilities` để khám phá thêm — tiết kiệm token.

```python
agent.tools.names()                          # liệt kê tất cả
agent.tools.search("mã hóa base64")          # tìm tool liên quan
agent.tools.call("hash_sha256", {"text": "abc"})
```

Nhóm tool: builtin (file/shell/http/calc/memory), text/encode/hash, data/json/csv, datetime, math, **finance** (lãi/trả góp/cipher), **NLP** (tokenize/keywords/levenshtein), **automation** (cron/duration/template/pipeline), **devops** (semver/cidr/log/dockerfile), **science** (đổi đơn vị/hình học/vật lý), **productivity** (todo/eisenhower/pomodoro), **convert** (ini/toml/base58), **validate** (email/luhn/isbn), **colorgeo** (hex↔rgb/haversine/datetime), **capabilities** (web_search/browser_fetch/image_gen/tts), **exec backends** (run_local/SSH).

Tool nguy hiểm (`shell`/`http_get`/`write_file`/`run_local`…) bị **gate** — cần `permission_cb` đồng ý:
```python
agent = Agent(permission_cb=lambda name, args: input(f"chạy {name}? [y/N] ") == "y")
```

---

## 7. Skills

**91 skills** dạng SKILL.md (chuẩn agentskills.io), là *procedural memory* (quy trình). Mỗi prompt chỉ chèn **≤15 skill liên quan** theo câu hỏi.

```python
agent.skills.all()                           # 91 skills
agent.skills.search("kubernetes deploy")     # tìm skill liên quan
agent.skills.get("rag-pipeline").body        # nội dung quy trình
agent.skills.create("my-flow", "mô tả", "1. bước...\n2. ...")  # tự thêm
```

Skill đặt trong `skills/*.md` (repo) hoặc `<data_dir>/skills/`. Phủ: ngôn ngữ lập trình, devops/cloud, data/ML, security, sản phẩm, ngành (y tế/luật/giáo dục), viết/comms.

---

## 8. Planner, subagents, multi-agent

```python
# Planner: chia mục tiêu → bước, thực thi tuần tự (có streaming)
agent.tools.call("plan_and_execute", {"goal": "nghiên cứu X và viết báo cáo"})
for ev in agent.planner.execute_stream("việc A và việc B"):
    print(ev)   # plan / step_start / step_output / done

# Subagents: chạy song song nhiều workstream
from hismes.agent.subagent import SubagentRunner
for r in SubagentRunner(agent).run_parallel(["task A", "task B", "task C"]):
    print(r.task, r.output)

# Multi-agent: Researcher → Critic → Synthesizer
from hismes.agent.collab import AgentTeam
for c in AgentTeam(agent).collaborate("nên dùng SQL hay NoSQL?", rounds=1):
    print(c.role, c.text)
```

---

## 9. MCP: client & server

**Client** — nạp tool từ MCP server ngoài vào registry:
```python
from hismes.mcp import MCPClient
c = MCPClient(["python", "server.py"])   # lệnh khởi chạy MCP server (stdio)
c.start()
n = c.register_into(agent.tools)         # đăng ký tool ngoài (prefix mcp_)
print(f"đã nạp {n} tool từ MCP server")
```

**Server** — expose 223 tool của Hismes cho agent/Claude khác:
```bash
hismes mcp-server          # đọc/ghi JSON-RPC qua stdio
```
```python
from hismes.mcp import handle_request
handle_request(agent, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
```

---

## 10. Gateway đa nền tảng

Đặt token cho kênh cần dùng rồi `hismes gateway` — tự bật mọi kênh có token:
```bash
export TELEGRAM_TOKEN=...            # @BotFather
export DISCORD_TOKEN=...             # bật intent MESSAGE CONTENT
export SLACK_APP_TOKEN=xapp-... SLACK_BOT_TOKEN=xoxb-...
export SIGNAL_BASE_URL=http://localhost:8080 SIGNAL_NUMBER=+84...
export WHATSAPP_PHONE_ID=... WHATSAPP_TOKEN=...
hismes gateway
```
- Telegram (long-poll), Discord (Gateway WS), Slack (Socket Mode), Signal (signal-cli-rest-api), WhatsApp (Meta Cloud webhook).
- Mỗi cuộc trò chuyện là một session riêng → memory tách biệt.

---

## 11. Web dashboard & REST API

```bash
hismes web                  # http://127.0.0.1:8800
HISMES_WEB_TOKEN=secret hismes web   # bật auth token cho /api/*
```
SPA: chat **SSE token-by-token**, tìm trong hội thoại, **đồ thị memory SVG**, traces.

REST API:
| Method · Đường dẫn | Chức năng |
|---|---|
| `GET /api/stats` | Thống kê tổng |
| `GET /api/health` | Chẩn đoán |
| `GET /api/sessions` | Danh sách phiên |
| `GET /api/memories` | Memory gần đây |
| `GET /api/skills` · `/api/tools` | Liệt kê skill/tool |
| `GET /api/search?q=` | Tìm trong hội thoại (FTS5) |
| `GET /api/graph` | Nodes/edges memory graph |
| `GET /api/traces` | Span quan sát |
| `GET /api/chat/stream?message=` | Chat SSE (token + tool events) |
| `GET /api/plan/stream?goal=` | Planner SSE |
| `POST /api/chat {message, session}` | Chat một lần |
| `POST /api/ingest {text, source}` | RAG ingest |

Auth: header `Authorization: Bearer <token>` hoặc `?token=` (cho EventSource).

---

## 12. Cron, plugins, secrets

```python
# Cron bền vững (lưu data/cron.json, tự khôi phục khi khởi động)
agent.add_cron("morning", 3600, "tóm tắt tin tức")
agent.scheduler.start()

# Secrets: env → <data_dir>/secrets.json
agent.secrets.get("MY_KEY")
```
**Plugins**: thả file `.py` vào `plugins/` hoặc `<data_dir>/plugins/`:
```python
from hismes.tools.registry import tool
@tool("reverse_text", "Đảo chuỗi",
      {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]})
def reverse_text(text): return {"reversed": text[::-1]}
# hoặc: def register(registry, agent): registry.add(Tool(...))
```

---

## 13. Observability & vận hành

```python
agent.tracer.recent()          # span LLM/tool gần nhất (tên, ms, lỗi)
agent.tracer.load_persisted()  # đọc data/traces.jsonl (bền vững + rotation)
agent.stats()["usage"]         # llm_calls + ước lượng prompt/completion tokens
agent.stats()["trace"]         # tổng hợp span theo loại
agent.health()                 # provider/FTS5/data-dir + vấn đề
```
CLI: `hismes doctor` (exit 1 nếu có vấn đề), `hismes traces`, `hismes sessions`.

---

## 14. Triển khai (Docker)

```bash
docker compose up -d                     # web dashboard → :8800
docker compose --profile gateway up -d   # + gateway đa kênh
```
- Dockerfile **multi-stage** (builder dựng wheel → runtime slim, chạy non-root).
- Cấu hình qua env (`HISMES_API_KEY`, `HISMES_MODEL`, `*_TOKEN`…).
- Dữ liệu bền vững trong volume `hismes-data` (memory DB, skill học, cron, traces).
- Public: đặt sau reverse proxy + HTTPS, bật `HISMES_WEB_TOKEN`.

---

## 15. Cấu hình (Config) đầy đủ

| Trường | Mặc định | Ý nghĩa |
|---|---|---|
| `provider` | `openai-compatible` | `openai-compatible` / `anthropic` / `gemini` |
| `base_url` | OpenRouter | endpoint OpenAI-compatible |
| `model` | claude-3.5-sonnet | tên model |
| `api_key` | env | chỉ RAM, không ghi đĩa |
| `data_dir` | `~/.hismes` | nơi lưu DB/skills/cron/traces |
| `system_prompt` | (mặc định) | prompt hệ thống |
| `max_tool_iterations` | 8 | số vòng gọi tool tối đa/lượt |
| `temperature` | 0.7 | |
| `max_retries` | 3 | retry khi 429/5xx |
| `min_interval` | 0.0 | giãn nhịp gọi LLM (giây) |
| `compress_threshold` | 40 | nén hội thoại khi vượt |
| `max_tools_per_call` | 24 | tool gửi LLM mỗi lượt (0 = tất cả) |
| `max_skills_in_prompt` | 15 | skill liên quan chèn prompt |

Env tiện ích: `HISMES_DATA_DIR`, `HISMES_HOST` (0.0.0.0 cho container), `HISMES_WEB_TOKEN`, `HISMES_SEARCH_URL` (SearXNG).

---

## 16. Khắc phục sự cố

| Triệu chứng | Xử lý |
|---|---|
| `doctor` báo "chưa cấu hình LLM" | Đang dùng EchoProvider — đặt `HISMES_API_KEY` |
| Lỗi encoding tiếng Việt (Windows) | CLI đã bọc UTF-8; chạy `chcp 65001` nếu vẫn lỗi |
| `memory_fts5: false` | SQLite thiếu FTS5 — tìm kiếm tự fallback LIKE (vẫn chạy) |
| Tool nguy hiểm bị từ chối | Cung cấp `permission_cb` cho phép |
| web `/api/*` trả 401 | Đặt header `Authorization: Bearer <HISMES_WEB_TOKEN>` |
| Gateway không nhận tin | Kiểm token + intent (Discord: MESSAGE CONTENT) |
| LLM lỗi 429 | RetryProvider tự retry; tăng `min_interval` để giãn nhịp |
| Prompt quá dài/tốn token | Giảm `max_tools_per_call` / `max_skills_in_prompt` |

---

Xem thêm: [README](../README.md) · [So sánh & chấm điểm vs Hermes](COMPARISON.md) · [CHANGELOG](../CHANGELOG.md).
