"""Vòng lặp agent: nhận tin nhắn → gọi model → thực thi tool → lặp đến khi xong.

Phối hợp: providers (LLM) + tools (registry) + memory (store) + skills (library).
Hỗ trợ permission callback để hỏi trước khi chạy tool nguy hiểm.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Callable

from ..config import Config
from ..memory.store import MemoryStore
from ..providers import build_provider
from ..providers.base import LLMProvider
from ..skills.loader import SkillLibrary
from ..tools.registry import ToolRegistry
from ..tools.builtin import register_builtin


@dataclass
class AgentEvent:
    """Sự kiện phát ra trong lúc xử lý (cho TUI/log)."""
    kind: str               # "tool_call" | "tool_result" | "text" | "permission"
    data: dict = field(default_factory=dict)


# permission_cb(tool_name, arguments) -> bool (cho phép chạy hay không)
PermissionCB = Callable[[str, dict], bool]


class Agent:
    def __init__(
        self,
        config: Config | None = None,
        provider: LLMProvider | None = None,
        permission_cb: PermissionCB | None = None,
    ):
        self.config = config or Config.load()
        from ..memory.embeddings import build_embedder
        self.store = MemoryStore(f"{self.config.data_dir}/hismes.db",
                                 embedder=build_embedder(self.config))
        self.tools = ToolRegistry()
        register_builtin(self.tools, store=self.store, workdir=self.config.data_dir)
        # Bộ tool mở rộng + capability registries + execution backend
        from ..tools.extra import register_extra
        from ..tools.capabilities import register_capabilities
        from ..exec_.backends import register_exec_tool
        from ..tools.community import register_community
        from ..tools.finance import register_finance
        from ..tools.nlp import register_nlp
        from ..tools.automation import register_automation
        register_extra(self.tools)
        register_capabilities(self.tools)
        register_exec_tool(self.tools)
        register_community(self.tools, workdir=self.config.data_dir)
        register_finance(self.tools)
        register_nlp(self.tools)
        register_automation(self.tools)
        from ..tools.devops import register_devops
        from ..tools.science import register_science
        from ..tools.productivity import register_productivity
        register_devops(self.tools)
        register_science(self.tools)
        register_productivity(self.tools, data_dir=self.config.data_dir)
        from ..tools.convert import register_convert
        from ..tools.validate import register_validate
        from ..tools.colorgeo import register_colorgeo
        register_convert(self.tools)
        register_validate(self.tools)
        register_colorgeo(self.tools)
        # Secret resolver (env + secrets.json)
        from ..secrets import SecretResolver
        self.secrets = SecretResolver(self.config.data_dir)
        # Meta-tool: tìm capability khác khi tool set bị thu gọn
        from .tool_select import register_search_capabilities, CORE_TOOLS
        register_search_capabilities(self)
        self._core_tools = CORE_TOOLS
        self.skills = SkillLibrary(f"{self.config.data_dir}/skills")
        self.skills.load_all()
        # Nạp thêm skill đóng gói sẵn ở ./skills (repo) nếu có
        import os as _os
        if _os.path.isdir("skills"):
            extra = SkillLibrary("skills")
            extra.load_all()
            for s in extra.all():
                self.skills._skills.setdefault(s.name, s)
        self.provider = provider or build_provider(self.config)
        self.permission_cb = permission_cb or (lambda n, a: True)
        # Subagent: tool spawn_subagents chạy nhiều workstream song song
        from .subagent import register_subagent_tool
        register_subagent_tool(self)
        # RAG: tool ingest_text / ingest_file → chunk vào memory, recall qua FTS5
        from ..memory.ingest import register_ingest_tools
        register_ingest_tools(self.tools, self.store)
        # Consolidation: tool consolidate_memory (dedup + forget)
        from ..memory.consolidate import register_consolidate_tool
        register_consolidate_tool(self.tools, self.store)
        # Memory graph: remember_linked / related_memories
        from ..memory.graph import register_graph_tools
        register_graph_tools(self.tools, self.store)
        # Multi-step planner: plan_and_execute
        from .planner import register_planner_tool
        register_planner_tool(self)
        # Multi-agent collaboration: collaborate (Researcher/Critic/Synthesizer)
        from .collab import register_collab_tool
        register_collab_tool(self)
        # Context compression: compress_context + bộ nén dùng trong chat
        from ..memory.compress import register_compress_tool, ContextCompressor
        register_compress_tool(self.tools, self)
        self.compressor = ContextCompressor(self.provider,
                                            threshold=getattr(self.config, "compress_threshold", 40))
        # Observability: tracer span cho mỗi LLM/tool call (ghi bền vững ra JSONL)
        from ..obs.tracer import Tracer
        self.tracer = Tracer(store_path=f"{self.config.data_dir}/traces.jsonl")
        # Plugins: nạp tool từ thư mục ngoài (data_dir/plugins + ./plugins)
        from .plugins import load_plugins
        self.plugins = load_plugins(self)
        # Cron bền vững: job dạng prompt, lưu ra đĩa, tự khôi phục khi khởi động
        from ..scheduler.cron import Scheduler
        self.scheduler = Scheduler(
            store_path=f"{self.config.data_dir}/cron.json",
            action_resolver=self._make_cron_action,
        )
        self.scheduler.load()
        # Theo dõi sử dụng (ước lượng token/chi phí)
        self.usage = {"llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0}

    # ── Usage tracking (ước lượng ~4 ký tự/token) ──
    def _track_usage(self, messages, tool_schemas, result_text: str) -> None:
        prompt_chars = sum(len(str(m.get("content") or "")) for m in messages)
        prompt_chars += sum(len(str(t)) for t in (tool_schemas or []))
        self.usage["llm_calls"] += 1
        self.usage["prompt_tokens"] += prompt_chars // 4
        self.usage["completion_tokens"] += len(result_text or "") // 4

    # ── Health/doctor: chẩn đoán hệ thống ──
    def health(self) -> dict:
        import os
        checks = {}
        checks["provider"] = {"name": self.provider.name,
                              "configured": self.provider.name != "echo"}
        checks["memory_fts5"] = self.store._fts
        checks["data_dir_writable"] = os.access(self.config.data_dir, os.W_OK)
        checks["tools"] = len(self.tools)
        checks["skills"] = len(self.skills.all())
        checks["plugins"] = list(self.plugins)
        checks["cron_jobs"] = len(self.scheduler.list())
        problems = []
        if not checks["provider"]["configured"]:
            problems.append("Chưa cấu hình LLM (đang dùng EchoProvider offline)")
        if not checks["memory_fts5"]:
            problems.append("SQLite không có FTS5 — tìm kiếm dùng LIKE fallback")
        if not checks["data_dir_writable"]:
            problems.append(f"Không ghi được data_dir: {self.config.data_dir}")
        return {"ok": not problems, "problems": problems, "checks": checks}

    # ── System prompt động (chèn skill index + profile) ──
    def _system_prompt(self, query: str | None = None) -> str:
        parts = [self.config.system_prompt]
        idx = self.skills.index_text(
            query=query, limit=getattr(self.config, "max_skills_in_prompt", 15))
        if idx:
            parts.append(idx)
        name = self.store.get_profile("name")
        if name:
            parts.append(f"The user's name is {name}.")
        return "\n\n".join(parts)

    def new_session(self) -> str:
        return uuid.uuid4().hex[:12]

    # ── Một lượt hội thoại (có thể phát events qua on_event) ──
    def chat(self, user_input: str, session: str | None = None,
             on_event: Callable[[AgentEvent], None] | None = None) -> str:
        session = session or "default"
        emit = on_event or (lambda e: None)
        self.store.log_message(session, "user", user_input)

        history = self.compressor.maybe_compress(
            self.store.session_history(session, limit=60))
        messages = [{"role": "system", "content": self._system_prompt(user_input)}]
        messages.extend(history)

        from .tool_select import select_tool_schemas
        tool_schemas = select_tool_schemas(self, user_input)
        final_text = ""

        for _ in range(self.config.max_tool_iterations):
            with self.tracer.span("llm.chat", kind="llm", model=self.config.model):
                result = self.provider.chat(
                    messages, tools=tool_schemas, model=self.config.model,
                    temperature=self.config.temperature,
                )
            self._track_usage(messages, tool_schemas, result.text)
            if not result.wants_tools:
                final_text = result.text
                emit(AgentEvent("text", {"text": final_text}))
                break

            # Ghi lượt assistant yêu cầu tool vào messages
            messages.append({
                "role": "assistant",
                "content": result.text or None,
                "tool_calls": [{
                    "id": tc.id, "type": "function",
                    "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                } for tc in result.tool_calls],
            })

            for tc in result.tool_calls:
                tool = self.tools.get(tc.name)
                emit(AgentEvent("tool_call", {"name": tc.name, "arguments": tc.arguments}))

                if tool and tool.dangerous and not self.permission_cb(tc.name, tc.arguments):
                    output = {"error": "permission denied by user"}
                else:
                    with self.tracer.span(f"tool.{tc.name}", kind="tool"):
                        output = self.tools.call(tc.name, tc.arguments)

                emit(AgentEvent("tool_result", {"name": tc.name, "output": output}))
                messages.append({
                    "role": "tool", "tool_call_id": tc.id,
                    "content": json.dumps(output, ensure_ascii=False),
                })
        else:
            final_text = final_text or "(đạt giới hạn số vòng gọi tool)"

        self.store.log_message(session, "assistant", final_text)
        return final_text

    # ── Streaming token-by-token (generator yield từng mẩu text) ──
    def chat_stream(self, user_input: str, session: str | None = None,
                    on_event=None):
        """Generator yield từng mẩu text của câu trả lời cuối. Tool events qua on_event."""
        session = session or "default"
        emit = on_event or (lambda e: None)
        self.store.log_message(session, "user", user_input)

        messages = [{"role": "system", "content": self._system_prompt(user_input)}]
        messages.extend(self.compressor.maybe_compress(
            self.store.session_history(session, limit=60)))
        from .tool_select import select_tool_schemas
        tool_schemas = select_tool_schemas(self, user_input)
        final_text = ""

        for _ in range(self.config.max_tool_iterations):
            result = None
            buf = []
            for kind, data in self.provider.stream(
                messages, tools=tool_schemas, model=self.config.model,
                temperature=self.config.temperature,
            ):
                if kind == "text":
                    buf.append(data)
                    emit(AgentEvent("token", {"text": data}))
                    yield data
                elif kind == "result":
                    result = data
            if result is None:
                break
            if not result.wants_tools:
                final_text = result.text or "".join(buf)
                break

            messages.append({
                "role": "assistant", "content": result.text or None,
                "tool_calls": [{
                    "id": tc.id, "type": "function",
                    "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                } for tc in result.tool_calls],
            })
            for tc in result.tool_calls:
                tool = self.tools.get(tc.name)
                emit(AgentEvent("tool_call", {"name": tc.name, "arguments": tc.arguments}))
                if tool and tool.dangerous and not self.permission_cb(tc.name, tc.arguments):
                    output = {"error": "permission denied by user"}
                else:
                    output = self.tools.call(tc.name, tc.arguments)
                emit(AgentEvent("tool_result", {"name": tc.name, "output": output}))
                messages.append({
                    "role": "tool", "tool_call_id": tc.id,
                    "content": json.dumps(output, ensure_ascii=False),
                })
        self.store.log_message(session, "assistant", final_text)

    # ── Cron: job chạy một prompt định kỳ (bền vững qua đĩa) ──
    def _make_cron_action(self, spec: dict):
        prompt = spec.get("prompt", "")

        def action():
            self.chat(prompt, session="cron")
        return action

    def add_cron(self, name: str, interval: float, prompt: str):
        """Lập lịch chạy `prompt` mỗi `interval` giây; lưu ra đĩa."""
        return self.scheduler.add(name, interval, self._make_cron_action({"prompt": prompt}),
                                  spec={"prompt": prompt})

    # ── Learning loop: tự sinh skill từ một quy trình thành công ──
    def learn_skill(self, name: str, description: str, steps: str):
        skill = self.skills.create(name, description, steps)
        self.store.remember(f"Học skill mới: {name} — {description}", tags="skill,learned")
        return skill

    def stats(self) -> dict:
        return {
            "provider": self.provider.name,
            "model": self.config.model,
            "tools": len(self.tools),
            "skills": len(self.skills.all()),
            "cron_jobs": len(self.scheduler.list()),
            "plugins": list(self.plugins),
            "memory_links": self.store.link_count(),
            "trace": self.tracer.stats(),
            "usage": self.usage,
            "memory": self.store.stats(),
        }

    def close(self) -> None:
        self.store.close()
