"""Giao diện dòng lệnh cho Hismes Agent.

Lệnh:
    hismes              # REPL tương tác
    hismes chat "..."   # một lượt chat rồi thoát
    hismes stats        # thống kê
    hismes skills       # liệt kê skill
    hismes config       # xem cấu hình hiện tại
    hismes web [port]   # Web dashboard (mặc định :8800, HISMES_WEB_TOKEN để bật auth)
    hismes gateway      # Gateway đa kênh (Telegram/Discord/Slack/Signal/WhatsApp)
    hismes eval         # Chạy bộ eval đo chất lượng agent
    hismes consolidate  # Dọn bộ nhớ (dedup + forget)
    hismes plan "..."   # Lập kế hoạch + thực thi, in từng bước
    hismes collab "..." # Nhiều vai cùng thảo luận một nhiệm vụ
    hismes traces       # Xem span đã ghi ra đĩa
    hismes version      # In phiên bản
    hismes doctor       # Chẩn đoán hệ thống (exit 1 nếu có vấn đề)
    hismes sessions     # Liệt kê phiên hội thoại
    hismes mcp-server   # Chạy như MCP server (expose tool qua stdio JSON-RPC)
"""

from __future__ import annotations

import io
import sys

# UTF-8 console (Windows)
try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
except Exception:
    pass

from ..agent.core import Agent, AgentEvent
from ..config import Config

SLASH = """Lệnh: /help /stats /skills /tools /cron /ingest <file> /model <m> /exit"""


def _ask_permission(name: str, args: dict) -> bool:
    try:
        ans = input(f"  ⚠ Cho phép chạy tool nguy hiểm '{name}' {args}? [y/N] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return ans in ("y", "yes", "c", "có")


def _on_event(e: AgentEvent) -> None:
    if e.kind == "tool_call":
        print(f"  🔧 {e.data['name']}({e.data['arguments']})")
    elif e.kind == "tool_result":
        out = e.data["output"]
        s = str(out)
        print(f"  ↳ {s[:200]}")


SLASH_CMDS = ["/help", "/stats", "/skills", "/tools", "/cron", "/ingest",
              "/model", "/exit", "/quit"]


def _setup_autocomplete():
    """Bật tab-autocomplete cho slash command nếu readline khả dụng."""
    try:
        import readline
    except ImportError:
        return

    def completer(text, state):
        if not text.startswith("/"):
            return None
        opts = [c for c in SLASH_CMDS if c.startswith(text)]
        return opts[state] if state < len(opts) else None

    readline.set_completer(completer)
    readline.parse_and_bind("tab: complete")


def _read_multiline() -> str:
    """Đọc input nhiều dòng: kết thúc dòng bằng '\\' để nối dòng tiếp theo."""
    line = input("\nYou> ")
    buf = [line]
    while line.rstrip().endswith("\\"):
        buf[-1] = buf[-1].rstrip()[:-1]   # bỏ dấu '\'
        line = input("... ")
        buf.append(line)
    return "\n".join(buf).strip()


def repl(agent: Agent) -> None:
    print(f"Hismes Agent · provider={agent.provider.name} · model={agent.config.model}")
    print(SLASH + "  (Tab để gợi ý, kết dòng bằng \\ để nhập nhiều dòng)")
    _setup_autocomplete()
    session = agent.new_session()
    while True:
        try:
            line = _read_multiline()
        except (EOFError, KeyboardInterrupt):
            print("\nTạm biệt!")
            break
        if not line:
            continue
        if line in ("/exit", "/quit"):
            break
        if line == "/help":
            print(SLASH); continue
        if line == "/stats":
            print(agent.stats()); continue
        if line == "/skills":
            for s in agent.skills.all():
                print(f"  - {s.name}: {s.description}")
            continue
        if line == "/tools":
            print("  " + ", ".join(agent.tools.names())); continue
        if line.startswith("/model "):
            agent.config.model = line.split(" ", 1)[1].strip()
            print(f"  model → {agent.config.model}"); continue
        if line == "/cron":
            for j in agent.scheduler.list():
                print(f"  - {j['name']} mỗi {j['interval']}s: {(j.get('spec') or {}).get('prompt','')}")
            continue
        if line.startswith("/ingest "):
            path = line.split(" ", 1)[1].strip()
            from ..memory.ingest import Ingestor
            print("  " + str(Ingestor(agent.store).ingest_file(path))); continue

        if line.startswith("/"):
            matches = [c for c in SLASH_CMDS if c.startswith(line.split()[0])]
            print("  Lệnh không rõ. Gợi ý: " + (", ".join(matches) or ", ".join(SLASH_CMDS)))
            continue

        # Streaming token-by-token ra terminal
        print("\nHismes> ", end="", flush=True)
        for tok in agent.chat_stream(line, session=session, on_event=_on_event):
            print(tok, end="", flush=True)
        print()


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    config = Config.load()
    agent = Agent(config=config, permission_cb=_ask_permission)

    if not argv:
        repl(agent)
        return 0

    cmd = argv[0]
    if cmd == "chat":
        text = " ".join(argv[1:]) or "hello"
        print(agent.chat(text, session=agent.new_session(), on_event=_on_event))
    elif cmd == "stats":
        import json
        print(json.dumps(agent.stats(), indent=2, ensure_ascii=False))
    elif cmd == "skills":
        for s in agent.skills.all():
            print(f"- {s.name}: {s.description}")
    elif cmd == "config":
        print(f"provider={config.provider} base_url={config.base_url} model={config.model} "
              f"key={'set' if config.api_key else 'MISSING'} data_dir={config.data_dir}")
    elif cmd == "eval":
        import json
        from ..eval.harness import default_suite
        report = default_suite().run(agent)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        agent.close()
        return 0 if report["passed"] == report["total"] else 1
    elif cmd == "consolidate":
        import json
        from ..memory.consolidate import Consolidator
        print(json.dumps(Consolidator(agent.store).run(), ensure_ascii=False))
    elif cmd == "version":
        from .. import __version__
        print(f"Hismes Agent {__version__}")
    elif cmd == "doctor":
        import json
        h = agent.health()
        print(json.dumps(h, indent=2, ensure_ascii=False))
        agent.close()
        return 0 if h["ok"] else 1
    elif cmd == "sessions":
        for s in agent.store.sessions():
            print(f"  {s['session']:16} {s['messages']:4} tin")
    elif cmd == "mcp-server":
        from ..mcp.server import serve_stdio
        serve_stdio(agent)   # đọc/ghi JSON-RPC qua stdio (cho MCP client khác)
    elif cmd == "traces":
        import json
        print(json.dumps(agent.tracer.load_persisted(limit=50), indent=2, ensure_ascii=False))
    elif cmd == "plan":
        goal = " ".join(argv[1:]) or "demo goal"
        for ev in agent.planner.execute_stream(goal):
            if ev["event"] == "step_start":
                print(f"  → [{ev['index']}/{ev['total']}] {ev['step']}")
            elif ev["event"] == "step_output":
                print(f"    {ev['output'][:200]}")
            elif ev["event"] == "done":
                print(f"  ✓ {ev['summary']}")
    elif cmd == "collab":
        task = " ".join(argv[1:]) or "nên dùng SQL hay NoSQL?"
        for c in agent.team.collaborate(task):
            print(f"\n[{c.role}] {c.text[:300]}")
    elif cmd == "web":
        import os
        from ..web.server import serve, DEFAULT_PORT
        port = int(argv[1]) if len(argv) > 1 else DEFAULT_PORT
        serve(agent, port=port, auth_token=os.getenv("HISMES_WEB_TOKEN") or None)
    elif cmd == "gateway":
        import os
        from ..gateway import (Gateway, TelegramChannel, DiscordChannel,
                               SlackChannel, SignalChannel, WhatsAppChannel)
        gw = Gateway(agent)
        if os.getenv("TELEGRAM_TOKEN"):
            gw.register(TelegramChannel(token=os.environ["TELEGRAM_TOKEN"]))
        if os.getenv("DISCORD_TOKEN"):
            gw.register(DiscordChannel(token=os.environ["DISCORD_TOKEN"]))
        if os.getenv("SLACK_APP_TOKEN") and os.getenv("SLACK_BOT_TOKEN"):
            gw.register(SlackChannel(app_token=os.environ["SLACK_APP_TOKEN"],
                                     bot_token=os.environ["SLACK_BOT_TOKEN"]))
        if os.getenv("SIGNAL_BASE_URL") and os.getenv("SIGNAL_NUMBER"):
            gw.register(SignalChannel(base_url=os.environ["SIGNAL_BASE_URL"],
                                      number=os.environ["SIGNAL_NUMBER"]))
        if os.getenv("WHATSAPP_PHONE_ID") and os.getenv("WHATSAPP_TOKEN"):
            gw.register(WhatsAppChannel(
                phone_id=os.environ["WHATSAPP_PHONE_ID"],
                token=os.environ["WHATSAPP_TOKEN"],
                verify_token=os.getenv("WHATSAPP_VERIFY_TOKEN", "hismes"),
                port=int(os.getenv("WHATSAPP_PORT", "8081"))))
        if not gw.channels:
            print("Cần ít nhất một kênh trong env: TELEGRAM_TOKEN / DISCORD_TOKEN / "
                  "SLACK_APP_TOKEN+SLACK_BOT_TOKEN / SIGNAL_BASE_URL+SIGNAL_NUMBER / "
                  "WHATSAPP_PHONE_ID+WHATSAPP_TOKEN.")
            return 1
        print(f"[Hismes] Gateway: {gw.stats()}. Ctrl+C để dừng.")
        gw.start()
        try:
            import time
            while True:
                time.sleep(5)
        except KeyboardInterrupt:
            print("\n[Hismes] Dừng gateway.")
    else:
        print(f"Lệnh không rõ: {cmd}\n{__doc__}")
        return 1
    agent.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
