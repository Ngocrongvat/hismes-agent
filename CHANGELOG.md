# Changelog

Tất cả thay đổi đáng chú ý của Hismes Agent. Theo [Keep a Changelog](https://keepachangelog.com)
và [Semantic Versioning](https://semver.org).

## [0.2.0] - 2026-06-08

### Added — Tools (40+ → 223)
- **Community pack**: git, file_search/grep, sqlite_query, json_path, flatten_json,
  text_diff/similarity, summarize_extractive, detect_language, sentiment,
  word_frequency, parse_url/rss, extract_links, jwt_decode, hmac_sha256,
  correlation, linear_regression, fibonacci, roman, morse.
- **Finance & crypto**: compound/simple interest, loan_payment, npv, future_value,
  roi, cagr, profit_margin, tip/discount/tax, convert_currency + classical ciphers
  (caesar/vigenere/atbash/xor/base32).
- **NLP nâng cao**: tokenize, ngrams, stopwords (vi+en), keywords, lexical_diversity,
  readability (Flesch), levenshtein, jaccard, cosine bag-of-words, extract_entities,
  spell_suggest, acronym.
- **Automation**: cron_next/cron_describe, parse_duration, humanize_seconds,
  next_weekday, render_template, run_pipeline.
- **DevOps/cloud**: semver_compare/bump, parse_dotenv, cidr_info, ip_in_cidr,
  ip_type, http_status_text, parse_log_line, dockerfile_lint.
- **Science/units**: convert length/mass/temperature/data/time/speed, geometry
  (circle/triangle/sphere/pythagoras/distance), physics (kinetic_energy/ohms_law/
  bmi), prime_factors, divisors, quadratic_roots, deg/rad.
- **Productivity**: todo_add/list/done/clear (bền vững JSON), eisenhower,
  pomodoro_plan, markdown_table, checklist.
- **Capability registries**: web_search, image_gen, tts, transcribe, browser_fetch.
- **Execution backends**: Local, SSH, Modal/Daytona adapters (run_local).

### Added — Features
- Smart tool selection (gửi ≤24 tool liên quan + `search_capabilities`).
- Vector embeddings (hashing offline / OpenAI) + hybrid recall.
- Memory graph (auto-link) + đồ thị SVG trên web.
- Context compression, memory consolidation (dedup/forget), RAG ingest.
- Multi-step planner (+streaming), multi-agent collaboration, subagents song song.
- Observability tracing (bền vững JSONL + rotation).
- Providers: OpenAI-compatible streaming, Anthropic native, retry/rate-limit,
  model catalog (200+).
- Gateway 5 nền tảng (Telegram/Discord/Slack/Signal/WhatsApp) + WebSocket RFC 6455.
- Web dashboard: SSE chat, session search, graph viz, traces, token auth.
- Cron bền vững, plugin system, secret sources, TUI multiline + autocomplete.
- Ops: health/doctor, session management (list/delete), usage tracking (token
  ước lượng), .env auto-load, context-aware skill selection.
- **MCP server** (expose 223 tool qua JSON-RPC stdio) + MCP client.
- **Gemini native adapter** (bên cạnh OpenAI-compatible + Anthropic).
- **web_search** backend DuckDuckGo mặc định (+ SearXNG khi cấu hình).
- Context compression nâng cao (giữ lượt đầu + tóm tắt giữa + gần nhất).
- **91 skills** (SKILL.md) + chọn lọc theo ngữ cảnh; thêm convert/validate/colorgeo
  tool pack.

### Fixed
- Thread-safe MemoryStore (per-thread SQLite + WAL) cho subagent/gateway.
- Bug parser cron (`*/N` nở thành mọi giá trị) → tính lịch đúng.
- SSE keep-alive treo client; os.fsync trên ổ tháo rời.

### Infrastructure
- Multi-stage Dockerfile + docker-compose (web + gateway profile).
- CI GitHub Actions (Python 3.11/3.12/3.13 + Docker build).
- **238 test offline**, zero-dependency core.

## [0.1.0]
- Initial: agent loop, memory (FTS5), skills, tools, CLI, MCP, gateway (Telegram), web.
