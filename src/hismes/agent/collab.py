"""Multi-agent collaboration — nhiều "vai" (role) cùng giải một nhiệm vụ.

Mỗi Role có system prompt riêng (vd Researcher, Critic, Synthesizer). Team chạy
theo vòng: mỗi role đọc transcript chung rồi đóng góp, dùng cùng provider của agent.
Kết quả là transcript các đóng góp — hữu ích cho debate/refine/pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Role:
    name: str
    system: str


@dataclass
class Contribution:
    role: str
    text: str


DEFAULT_ROLES = [
    Role("Researcher", "Bạn là Researcher: nêu các sự kiện và góc nhìn liên quan, ngắn gọn."),
    Role("Critic", "Bạn là Critic: chỉ ra điểm yếu, rủi ro, thiếu sót của các ý trước."),
    Role("Synthesizer", "Bạn là Synthesizer: tổng hợp thành kết luận hành động rõ ràng."),
]


class AgentTeam:
    def __init__(self, agent, roles: list[Role] | None = None):
        self.agent = agent
        self.roles = roles or DEFAULT_ROLES

    def collaborate(self, task: str, rounds: int = 1) -> list[Contribution]:
        transcript = [{"role": "user", "content": task}]
        contributions: list[Contribution] = []
        for _ in range(max(1, rounds)):
            for role in self.roles:
                msgs = [{"role": "system", "content": role.system}] + transcript
                with self.agent.tracer.span(f"collab.{role.name}", kind="agent"):
                    res = self.agent.provider.chat(
                        msgs, tools=None, model=self.agent.config.model,
                        temperature=self.agent.config.temperature)
                text = res.text or ""
                contributions.append(Contribution(role.name, text))
                transcript.append({"role": "assistant", "content": f"[{role.name}] {text}"})
        return contributions


def register_collab_tool(agent) -> None:
    from ..tools.registry import Tool
    team = AgentTeam(agent)

    def collaborate(task: str, rounds: int = 1) -> dict:
        contribs = team.collaborate(task, rounds=rounds)
        return {"task": task, "contributions": [{"role": c.role, "text": c.text}
                                                 for c in contribs]}

    agent.tools.add(Tool(
        "collaborate",
        "Cho nhiều vai (Researcher/Critic/Synthesizer) cùng thảo luận một nhiệm vụ.",
        {"type": "object",
         "properties": {"task": {"type": "string"}, "rounds": {"type": "integer"}},
         "required": ["task"]}, collaborate))
    agent.team = team
