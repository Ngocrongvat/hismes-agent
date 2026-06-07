"""Smoke + unit tests cho Hermes Agent core (offline, dùng EchoProvider)."""

import tempfile

import pytest

from hermes.config import Config
from hermes.agent.core import Agent
from hermes.memory.store import MemoryStore
from hermes.tools.registry import ToolRegistry, Tool
from hermes.tools.builtin import register_builtin
from hermes.skills.loader import SkillLibrary
from hermes.scheduler.cron import Scheduler


@pytest.fixture
def agent():
    d = tempfile.mkdtemp()
    a = Agent(config=Config(data_dir=d, api_key=None))  # → EchoProvider
    yield a
    a.close()


def test_agent_boots_with_echo(agent):
    assert agent.provider.name == "echo"
    assert len(agent.tools) >= 8
    assert agent.stats()["memory"]["memories"] == 0


def test_echo_roundtrip(agent):
    reply = agent.chat("xin chào")
    assert "xin chào" in reply


def test_memory_remember_recall():
    s = MemoryStore(tempfile.mkdtemp() + "/m.db")
    s.remember("LangChain là framework cho LLM", tags="llm")
    s.remember("Hermes là agent tự cải thiện", tags="agent")
    hits = s.recall("framework LLM")
    assert any("LangChain" in m.content for m in hits)


def test_memory_profile():
    s = MemoryStore(tempfile.mkdtemp() + "/m.db")
    s.set_profile("name", "Ngocrong")
    assert s.get_profile("name") == "Ngocrong"


def test_agent_remember_via_tool(agent):
    agent.chat("hãy ghi nhớ: tôi thích Python")
    hits = agent.store.recall("Python")
    assert hits  # tool remember đã chạy


def test_tools_calculate():
    reg = ToolRegistry()
    register_builtin(reg)
    out = reg.call("calculate", {"expression": "2+3*4"})
    assert out["result"] == 14


def test_tool_schema_openai_shape():
    reg = ToolRegistry()
    register_builtin(reg)
    sch = reg.schemas()
    assert all(s["type"] == "function" and "name" in s["function"] for s in sch)


def test_dangerous_flag():
    reg = ToolRegistry()
    register_builtin(reg)
    assert reg.get("shell").dangerous is True
    assert reg.get("now").dangerous is False


def test_skill_create_and_load():
    d = tempfile.mkdtemp()
    lib = SkillLibrary(d)
    lib.create("deploy", "Triển khai app", "1. test\n2. build\n3. ship")
    lib2 = SkillLibrary(d)
    assert lib2.load_all() == 1
    assert lib2.get("deploy").description == "Triển khai app"


def test_learn_skill(agent):
    agent.learn_skill("greet", "Chào hỏi", "Nói xin chào")
    assert agent.skills.get("greet") is not None
    assert agent.store.recall("skill")  # đã lưu memory về việc học


def test_scheduler_tick():
    sch = Scheduler()
    hits = {"n": 0}
    sch.add("inc", interval=0, action=lambda: hits.__setitem__("n", hits["n"] + 1))
    sch.tick()
    assert hits["n"] == 1
