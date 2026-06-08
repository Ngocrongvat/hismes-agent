"""Tests cho thư viện skill mở rộng (quét từ chuẩn cộng đồng GitHub)."""

import tempfile

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.skills.loader import SkillLibrary


@pytest.fixture
def agent():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    yield a
    a.close()


def test_skill_library_size(agent):
    assert len(agent.skills.all()) >= 85


def test_no_duplicate_skill_names(agent):
    names = [s.name for s in agent.skills.all()]
    assert len(names) == len(set(names))


def test_skill_search_relevance(agent):
    hits = agent.skills.search("kubernetes terraform cloud deploy", limit=10)
    names = {s.name for s in hits}
    assert "kubernetes-deploy" in names or "terraform-iac" in names


def test_system_prompt_bounded_with_query(agent):
    import re
    sp = agent._system_prompt("triển khai kubernetes lên cloud")
    n = len(re.findall(r"^- ", sp, re.M))
    assert n <= agent.config.max_skills_in_prompt + 1
    assert "kubernetes-deploy" in sp


def test_new_skill_categories(agent):
    names = {s.name for s in agent.skills.all()}
    expected = {"python-best-practices", "kubernetes-deploy", "feature-engineering",
                "oauth-setup", "roadmap-planning", "legal-contract-review",
                "incident-postmortem", "i18n-setup"}
    assert expected <= names


def test_all_skills_have_metadata(agent):
    for s in agent.skills.all():
        assert s.name and s.description and s.body, f"skill thiếu metadata: {s.name}"


def test_key_skill_categories_present(agent):
    names = {s.name for s in agent.skills.all()}
    expected = {"rag-pipeline", "knowledge-graph", "text-to-sql", "build-mcp-server",
                "threat-model", "prompt-engineering", "ci-cd-pipeline",
                "frontend-design", "competitive-analysis", "decision-matrix"}
    missing = expected - names
    assert not missing, f"thiếu skill: {missing}"


def test_skill_index_text_for_prompt(agent):
    idx = agent.skills.index_text()
    assert "Available skills" in idx
    assert "rag-pipeline" in idx


def test_repo_skills_parse_standalone():
    # SkillLibrary đọc trực tiếp ./skills (frontmatter chuẩn agentskills.io)
    lib = SkillLibrary("skills")
    n = lib.load_all()
    assert n >= 40
    s = lib.get("rag-pipeline")
    assert s and "RAG" in s.description.upper() or "rag" in s.name
