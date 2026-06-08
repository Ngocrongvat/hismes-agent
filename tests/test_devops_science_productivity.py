"""Tests cho devops/cloud, science/units, productivity/notes packs."""

import tempfile

import pytest

from hismes.tools.registry import ToolRegistry
from hismes.tools.devops import register_devops
from hismes.tools.science import register_science
from hismes.tools.productivity import register_productivity, TodoStore


@pytest.fixture
def dev():
    r = ToolRegistry(); register_devops(r); return r


@pytest.fixture
def sci():
    r = ToolRegistry(); register_science(r); return r


@pytest.fixture
def prod():
    r = ToolRegistry(); register_productivity(r, data_dir=tempfile.mkdtemp()); return r


# ── DevOps ──
def test_semver_compare(dev):
    assert dev.call("semver_compare", {"a": "1.2.0", "b": "1.10.0"})["result"] == -1
    assert dev.call("semver_compare", {"a": "2.0.0", "b": "2.0.0"})["result"] == 0


def test_semver_bump(dev):
    assert dev.call("semver_bump", {"version": "1.2.3", "part": "major"})["version"] == "2.0.0"
    assert dev.call("semver_bump", {"version": "1.2.3", "part": "patch"})["version"] == "1.2.4"


def test_parse_dotenv(dev):
    out = dev.call("parse_dotenv", {"text": '# c\nA=1\nB="hai"\n\nC=three'})
    assert out["env"] == {"A": "1", "B": "hai", "C": "three"}


def test_cidr_info(dev):
    out = dev.call("cidr_info", {"cidr": "192.168.1.0/24"})
    assert out["num_addresses"] == 256 and out["usable_hosts"] == 254
    assert out["broadcast"] == "192.168.1.255"


def test_ip_in_cidr_and_type(dev):
    assert dev.call("ip_in_cidr", {"ip": "10.0.0.5", "cidr": "10.0.0.0/8"})["in_range"]
    assert dev.call("ip_type", {"ip": "192.168.0.1"})["private"]


def test_http_status_text(dev):
    out = dev.call("http_status_text", {"code": 404})
    assert out["phrase"] == "Not Found"


def test_parse_log_line(dev):
    out = dev.call("parse_log_line", {"line": '2026-06-08 10:00:00 ERROR 10.0.0.1 "GET" 500'})
    assert out["level"] == "ERROR" and out["status"] == 500 and out["ip"] == "10.0.0.1"


def test_dockerfile_lint(dev):
    out = dev.call("dockerfile_lint", {"text": "FROM python:latest\nRUN echo hi"})
    assert not out["ok"]
    assert any("latest" in i for i in out["issues"])
    assert any("CMD" in i for i in out["issues"])


# ── Science ──
def test_convert_length(sci):
    assert sci.call("convert_length", {"value": 1, "from": "km", "to": "m"})["result"] == 1000.0


def test_convert_temperature(sci):
    assert sci.call("convert_temperature", {"value": 0, "from": "c", "to": "f"})["result"] == 32.0
    assert sci.call("convert_temperature", {"value": 0, "from": "c", "to": "k"})["result"] == 273.15


def test_convert_data_size(sci):
    assert sci.call("convert_data_size", {"value": 1, "from": "gb", "to": "mb"})["result"] == 1024.0


def test_geometry(sci):
    assert abs(sci.call("circle_area", {"radius": 1})["area"] - 3.1416) < 0.001
    assert sci.call("pythagoras", {"a": 3, "b": 4})["hypotenuse"] == 5.0
    assert sci.call("triangle_area", {"base": 6, "height": 4})["area"] == 12.0


def test_physics(sci):
    assert sci.call("kinetic_energy", {"mass": 2, "velocity": 3})["joules"] == 9.0
    assert sci.call("ohms_law", {"current": 2, "resistance": 3})["voltage"] == 6.0
    assert sci.call("bmi", {"weight": 70, "height": 1.75})["category"] == "bình thường"


def test_number_theory(sci):
    assert sci.call("prime_factors", {"n": 60})["factors"] == [2, 2, 3, 5]
    assert sci.call("divisors", {"n": 12})["divisors"] == [1, 2, 3, 4, 6, 12]
    assert sci.call("quadratic_roots", {"a": 1, "b": -3, "c": 2})["roots"] == [1.0, 2.0]


def test_angle_conversion(sci):
    assert abs(sci.call("deg_to_rad", {"degrees": 180})["radians"] - 3.14159) < 0.001


# ── Productivity ──
def test_todo_lifecycle():
    store = TodoStore(tempfile.mkdtemp() + "/t.json")
    a = store.add("việc 1", priority=1)
    store.add("việc 2", priority=3)
    assert len(store.list()) == 2
    store.done(a["id"])
    assert len(store.list()) == 1                 # ẩn việc đã xong
    assert store.clear_done() == 1


def test_todo_persists(tmp_path):
    p = str(tmp_path / "t.json")
    TodoStore(p).add("nhớ tôi")
    assert any(i["text"] == "nhớ tôi" for i in TodoStore(p).list())   # đọc lại từ đĩa


def test_todo_tools(prod):
    prod.call("todo_add", {"text": "A", "priority": 1})
    out = prod.call("todo_list", {})
    assert out["todos"][0]["text"] == "A"


def test_eisenhower(prod):
    out = prod.call("eisenhower", {"tasks": [
        {"text": "X", "urgent": True, "important": True},
        {"text": "Y", "urgent": False, "important": True},
        {"text": "Z", "urgent": True, "important": False},
        {"text": "W", "urgent": False, "important": False}]})
    assert out["do_now"] == ["X"] and out["schedule"] == ["Y"]
    assert out["delegate"] == ["Z"] and out["drop"] == ["W"]


def test_pomodoro_plan(prod):
    out = prod.call("pomodoro_plan", {"total_minutes": 120})
    assert out["cycles"] == 4 and out["total_focus"] == 100


def test_markdown_table(prod):
    out = prod.call("markdown_table", {"headers": ["A", "B"], "rows": [[1, 2], [3, 4]]})
    assert "| A | B |" in out["markdown"] and "| 1 | 2 |" in out["markdown"]


def test_checklist(prod):
    assert prod.call("checklist", {"items": ["x", "y"]})["markdown"] == "- [ ] x\n- [ ] y"
