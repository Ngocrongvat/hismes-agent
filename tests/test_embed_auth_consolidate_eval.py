"""Tests: embeddings/semantic search, web auth, consolidation, eval harness."""

import json
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from hismes.config import Config
from hismes.agent.core import Agent
from hismes.memory.store import MemoryStore
from hismes.memory.embeddings import HashingEmbedder, cosine, build_embedder
from hismes.memory.consolidate import Consolidator
from hismes.eval.harness import default_suite, EvalHarness, EvalCase
from hismes.web.server import make_handler


# ── 1. Embeddings / semantic search ──
def test_hashing_embedder_deterministic():
    e = HashingEmbedder(dim=64)
    v1, v2 = e.embed("machine learning"), e.embed("machine learning")
    assert v1 == v2 and len(v1) == 64
    assert abs(sum(x * x for x in v1) - 1.0) < 1e-6   # L2-normalized


def test_cosine_similar_more_than_unrelated():
    e = HashingEmbedder(dim=256)
    base = e.embed("con mèo dễ thương")
    near = e.embed("con mèo đáng yêu dễ thương")
    far = e.embed("phương trình vi phân tuyến tính")
    assert cosine(base, near) > cosine(base, far)


def test_semantic_recall_finds_by_overlap():
    store = MemoryStore(tempfile.mkdtemp() + "/m.db", embedder=HashingEmbedder())
    store.remember("Python là ngôn ngữ lập trình thông dụng")
    store.remember("Mèo là loài động vật có vú")
    hits = store.semantic_recall("ngôn ngữ lập trình Python", limit=1)
    assert hits and "Python" in hits[0].content


def test_hybrid_recall_merges():
    store = MemoryStore(tempfile.mkdtemp() + "/m.db", embedder=HashingEmbedder())
    store.remember("FastAPI là web framework Python")
    hits = store.hybrid_recall("Python framework")
    assert any("FastAPI" in m.content for m in hits)


def test_build_embedder_offline_is_hashing():
    assert build_embedder(Config(data_dir=tempfile.mkdtemp(), api_key=None)).name == "hashing"


# ── 2. Web auth ──
@pytest.fixture
def secure_web():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(a, auth_token="secret"))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    srv.shutdown(); a.close()


def test_api_blocked_without_token(secure_web):
    with pytest.raises(urllib.error.HTTPError) as ei:
        urllib.request.urlopen(secure_web + "/api/stats", timeout=5)
    assert ei.value.code == 401


def test_api_ok_with_bearer(secure_web):
    req = urllib.request.Request(secure_web + "/api/stats",
                                 headers={"Authorization": "Bearer secret"})
    with urllib.request.urlopen(req, timeout=5) as r:
        assert "provider" in json.loads(r.read().decode())


def test_api_ok_with_query_token(secure_web):
    with urllib.request.urlopen(secure_web + "/api/stats?token=secret", timeout=5) as r:
        assert r.status == 200


def test_index_open_without_token(secure_web):
    with urllib.request.urlopen(secure_web + "/", timeout=5) as r:
        assert r.status == 200


# ── 3. Consolidation ──
def test_dedup_removes_duplicates():
    store = MemoryStore(tempfile.mkdtemp() + "/m.db")   # không embedder → so khớp chuẩn hóa
    store.remember("Trời hôm nay đẹp")
    store.remember("trời hôm nay đẹp")   # trùng (chuẩn hóa)
    store.remember("Khác hẳn nội dung")
    removed = Consolidator(store).dedup()
    assert removed == 1
    assert store.stats()["memories"] == 2


def test_forget_old_but_keeps_protected():
    store = MemoryStore(tempfile.mkdtemp() + "/m.db")
    old = store.remember("ghi chú cũ", tags="note")
    skill = store.remember("skill quan trọng", tags="skill")
    # đẩy created_at về quá khứ
    store.db.execute("UPDATE memories SET created_at=0")
    store.db.commit()
    removed = Consolidator(store).forget(max_age_days=1)
    assert removed == 1   # chỉ xóa note, giữ skill
    remaining = [m.content for m in store.all_memories()]
    assert "skill quan trọng" in remaining


def test_consolidate_tool_registered():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    try:
        assert a.tools.get("consolidate_memory") is not None
    finally:
        a.close()


# ── 4. Eval harness ──
def test_default_suite_all_pass():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    try:
        report = default_suite().run(a)
        assert report["total"] == 4
        assert report["passed"] == report["total"], report
        assert report["pass_rate"] == 1.0
    finally:
        a.close()


def test_harness_reports_failure():
    a = Agent(config=Config(data_dir=tempfile.mkdtemp(), api_key=None))
    try:
        h = EvalHarness([EvalCase("always_fail", "hi", lambda r, e, ag: False)])
        rep = h.run(a)
        assert rep["passed"] == 0 and rep["pass_rate"] == 0.0
    finally:
        a.close()
