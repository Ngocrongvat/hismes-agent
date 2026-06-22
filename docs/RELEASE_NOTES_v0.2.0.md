# Hismes Agent v0.2.0

Self-improving AI agent framework — **zero-dependency core** (chỉ stdlib Python 3.11+),
model-flexible, self-hosted. Kiến trúc lấy cảm hứng từ
[Hermes Agent (NousResearch)](https://github.com/NousResearch/hermes-agent); bản hiện
thực gốc, độc lập, MIT.

> **223 tools · 91 skills · 238 test offline · CI 3 phiên bản Python.**
> Chạy được ngay không cần API key (EchoProvider offline); cắm key để dùng LLM thật.

---

## ✨ Điểm nổi bật

- **🧠 Bộ nhớ đa tầng**: SQLite FTS5 + semantic vector (hybrid recall) + memory graph
  (tự liên kết) + context compression + consolidation (dedup/forget) + RAG ingest.
- **🛠️ 223 tools** trong 16 pack (text/data/hash/math/finance/NLP/devops/science/
  productivity/convert/validate/colorgeo/automation/media/exec). **Smart selection**
  chỉ gửi ≤24 tool liên quan/lượt + meta-tool `search_capabilities` → tiết kiệm token.
- **📚 91 skills** (SKILL.md, agentskills.io) làm *procedural memory*; chèn ≤15 skill
  liên quan vào prompt theo ngữ cảnh.
- **🤖 Điều phối**: multi-step planner (+streaming), multi-agent collaboration
  (Researcher/Critic/Synthesizer), subagents chạy song song.
- **🔌 MCP client + server**: vừa nạp tool từ server ngoài, vừa expose 223 tool của
  mình cho agent/Claude khác qua JSON-RPC stdio.
- **🌐 Providers model-flexible**: OpenAI-compatible (streaming), Anthropic native,
  Google Gemini native; retry/rate-limit; model catalog 200+; chạy local (LM Studio/
  llama.cpp/vLLM).
- **📡 Gateway 5 nền tảng**: Telegram, Discord, Slack, Signal, WhatsApp (WebSocket
  RFC 6455 tự viết, zero-dep).
- **🖥️ Web dashboard**: chat SSE token-by-token, tìm trong hội thoại, đồ thị memory
  SVG, traces, REST API đầy đủ, token auth multi-user.
- **🔭 Observability & Ops**: tracing span (bền vững JSONL + rotation), `doctor`,
  session management, usage/token tracking, `.env` auto-load.
- **🧩 Mở rộng**: plugin system (nạp tool từ thư mục `.py`), cron bền vững (tự khôi
  phục), secret sources, execution backends (Local/SSH + Modal/Daytona adapter).

## 🚀 Bắt đầu nhanh

```bash
# Chạy thử offline (không cần cài gì)
PYTHONPATH=src python -m hismes.cli.main

# Cắm LLM thật qua .env
echo "HISMES_BASE_URL=https://openrouter.ai/api/v1" > .env
echo "HISMES_MODEL=anthropic/claude-3.5-sonnet"    >> .env
echo "HISMES_API_KEY=sk-..."                        >> .env

# Web dashboard
PYTHONPATH=src python -m hismes.cli.main web        # http://127.0.0.1:8800
```

Hướng dẫn chi tiết (kèm phần **dành cho người mới bắt đầu**): [docs/GUIDE.md](docs/GUIDE.md).

## 🔒 An toàn

- API key chỉ giữ trong RAM, **không ghi đĩa**.
- Tool nguy hiểm (shell/http/write/run_local) **xin phép** trước khi chạy.
- Web mở Internet: bật `HISMES_WEB_TOKEN` để yêu cầu token cho `/api/*`.

## 🐛 Sửa lỗi đáng chú ý

- Thread-safe MemoryStore (mỗi thread một connection SQLite + WAL) cho subagent/gateway.
- Bug parser cron (`*/N` nở thành mọi giá trị) → tính lịch kế tiếp đúng.
- SSE keep-alive làm client treo; `os.fsync` trên ổ tháo rời.

## 📊 So với Hermes Agent

Parity kiến trúc **>98%**; điểm tổng theo 36 hạng mục: **Hismes 7.94 vs Hermes 8.22**
(Hismes thắng 12 · hòa 9 · thua 15). Hismes vượt ở web dashboard, observability,
RAG, số lượng tool, CI/test, planner/collab. Khoảng cách còn lại chủ yếu là hệ sinh
thái + model fine-tune + độ chín production (không thuộc kiến trúc). Chi tiết:
[docs/COMPARISON.md](docs/COMPARISON.md).

## 🏗️ Hạ tầng

- Multi-stage Dockerfile + docker-compose (web + gateway profile).
- CI GitHub Actions (Python 3.11/3.12/3.13 + Docker build).
- **238 test offline**, zero-dependency core.

---

**Full Changelog**: [CHANGELOG.md](CHANGELOG.md) · Cài đặt: `pip install .` hoặc `uv sync`.
