"""Memory consolidation — gộp trùng lặp và quên dần (giảm nhiễu bộ nhớ).

- dedup(): tìm các memory gần trùng (cosine ≥ threshold nếu có embedder, ngược lại
  so khớp chuẩn hóa) và bỏ bản sao, giữ bản cũ nhất.
- forget(): xóa memory cũ quá `max_age_days` và không thuộc tag bảo vệ.
- run(): chạy cả hai, trả thống kê.
"""

from __future__ import annotations

import json
import re
import time

PROTECTED_TAGS = {"skill", "profile", "pinned"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


class Consolidator:
    def __init__(self, store):
        self.store = store

    # ── Gộp trùng ──
    def dedup(self, threshold: float = 0.92) -> int:
        rows = self.store.db.execute(
            "SELECT id, content, tags, created_at FROM memories ORDER BY id").fetchall()
        if len(rows) < 2:
            return 0
        vectors = {}
        if self.store.embedder is not None:
            for r in self.store.db.execute("SELECT memory_id, vector FROM memory_vectors"):
                try:
                    vectors[r["memory_id"]] = json.loads(r["vector"])
                except (ValueError, TypeError):
                    pass

        from .embeddings import cosine
        kept: list = []
        remove: list[int] = []
        for r in rows:
            dup = False
            for k in kept:
                if vectors and r["id"] in vectors and k["id"] in vectors:
                    sim = cosine(vectors[r["id"]], vectors[k["id"]])
                    if sim >= threshold:
                        dup = True
                        break
                elif _norm(r["content"]) == _norm(k["content"]):
                    dup = True
                    break
            if dup:
                remove.append(r["id"])
            else:
                kept.append(r)
        for mid in remove:
            self._delete(mid)
        if remove:
            self.store.db.commit()
        return len(remove)

    # ── Quên dần ──
    def forget(self, max_age_days: float = 90.0) -> int:
        cutoff = time.time() - max_age_days * 86400
        rows = self.store.db.execute(
            "SELECT id, tags, created_at FROM memories WHERE created_at < ?", (cutoff,)).fetchall()
        removed = 0
        for r in rows:
            tags = set((r["tags"] or "").split(","))
            if tags & PROTECTED_TAGS:
                continue
            self._delete(r["id"])
            removed += 1
        if removed:
            self.store.db.commit()
        return removed

    def _delete(self, mid: int) -> None:
        self.store.db.execute("DELETE FROM memories WHERE id=?", (mid,))
        self.store.db.execute("DELETE FROM memory_vectors WHERE memory_id=?", (mid,))
        if self.store._fts:
            try:
                self.store.db.execute(
                    "INSERT INTO memories_fts(memories_fts, rowid) VALUES('delete', ?)", (mid,))
            except Exception:
                pass

    def run(self, threshold: float = 0.92, max_age_days: float = 90.0) -> dict:
        return {"deduped": self.dedup(threshold), "forgotten": self.forget(max_age_days)}


def register_consolidate_tool(registry, store) -> None:
    from ..tools.registry import Tool
    con = Consolidator(store)
    registry.add(Tool(
        "consolidate_memory",
        "Dọn bộ nhớ: gộp memory trùng lặp và quên những memory quá cũ.",
        {"type": "object",
         "properties": {"max_age_days": {"type": "number"}}},
        lambda max_age_days=90.0: con.run(max_age_days=max_age_days),
    ))
