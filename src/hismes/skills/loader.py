"""Nạp & tự sinh skill dạng SKILL.md.

Định dạng (agentskills.io): frontmatter YAML đơn giản giữa cặp '---', phần thân
là hướng dẫn (procedural memory). Parser tối giản, không cần PyYAML.

    ---
    name: deploy
    description: Triển khai ứng dụng lên VPS
    ---
    1. Chạy test
    2. Build
    3. rsync lên server
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Skill:
    name: str
    description: str
    body: str
    path: str | None = None


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    meta: dict = {}
    body = text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.DOTALL)
    if m:
        block, body = m.group(1), m.group(2)
        for line in block.splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                meta[k.strip()] = v.strip().strip('"\'')
    return meta, body.strip()


class SkillLibrary:
    def __init__(self, skills_dir: str):
        self.dir = Path(skills_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._skills: dict[str, Skill] = {}

    def load_all(self) -> int:
        self._skills.clear()
        for f in sorted(self.dir.glob("**/*.md")):
            meta, body = _parse_frontmatter(f.read_text(encoding="utf-8"))
            name = meta.get("name") or f.stem
            self._skills[name] = Skill(
                name=name, description=meta.get("description", ""),
                body=body, path=str(f),
            )
        return len(self._skills)

    def get(self, name: str) -> Skill | None:
        return self._skills.get(name)

    def all(self) -> list[Skill]:
        return list(self._skills.values())

    def search(self, query: str, limit: int = 12) -> list[Skill]:
        """Xếp hạng skill theo độ trùng từ khóa với (tên + mô tả)."""
        qt = set(re.findall(r"\w+", (query or "").lower(), re.UNICODE))
        if not qt:
            return list(self._skills.values())[:limit]
        scored = []
        for s in self._skills.values():
            st = set(re.findall(r"\w+", (s.name + " " + s.description).lower(), re.UNICODE))
            overlap = len(qt & st)
            if overlap:
                scored.append((overlap, s))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in scored[:limit]]

    def index_text(self, query: str | None = None, limit: int | None = None) -> str:
        """Tóm tắt skill để chèn system prompt. Có query → chỉ liệt kê skill liên quan
        (tránh phình prompt khi có nhiều skill)."""
        if not self._skills:
            return ""
        if query is not None and limit and len(self._skills) > limit:
            chosen = self.search(query, limit=limit)
            header = (f"Relevant skills ({len(chosen)}/{len(self._skills)}; "
                      "dùng search_capabilities/skill khác nếu cần):")
        else:
            chosen = list(self._skills.values())
            header = "Available skills (procedural memory):"
        lines = [header]
        for s in chosen:
            lines.append(f"- {s.name}: {s.description}")
        return "\n".join(lines)

    def create(self, name: str, description: str, body: str) -> Skill:
        """Agent tự sinh skill từ kinh nghiệm (learning loop)."""
        safe = re.sub(r"[^a-zA-Z0-9_-]", "-", name).strip("-").lower() or "skill"
        path = self.dir / f"{safe}.md"
        content = f"---\nname: {name}\ndescription: {description}\n---\n{body.strip()}\n"
        path.write_text(content, encoding="utf-8")
        skill = Skill(name=name, description=description, body=body.strip(), path=str(path))
        self._skills[name] = skill
        return skill
