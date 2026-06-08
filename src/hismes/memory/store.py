"""Bộ nhớ bền vững dựa trên SQLite + FTS5.

- memories: kiến thức agent tự lưu (full-text search qua FTS5, fallback LIKE).
- messages: lịch sử hội thoại theo session (tìm kiếm được).
- profile: hồ sơ người dùng dạng key/value bền vững.

Toàn bộ dùng sqlite3 stdlib — không phụ thuộc ngoài.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Memory:
    id: int
    content: str
    tags: str
    created_at: float
    score: float = 0.0


class MemoryStore:
    def __init__(self, db_path: str, embedder=None):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db_path = db_path
        # Mỗi thread (subagent/gateway) một connection riêng tới cùng file →
        # không chia sẻ con trỏ giữa các thread. WAL + busy_timeout cho ghi đồng thời.
        self._local = threading.local()
        self.embedder = embedder            # nếu có → bật semantic vector search
        self._fts = self._detect_fts5()
        self._init_schema()

    @property
    def db(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self._db_path, check_same_thread=False, timeout=30)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA busy_timeout=30000")
            except sqlite3.OperationalError:
                pass
            self._local.conn = conn
        return conn

    def _detect_fts5(self) -> bool:
        try:
            self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS _fts_probe USING fts5(x)")
            self.db.execute("DROP TABLE IF EXISTS _fts_probe")
            return True
        except sqlite3.OperationalError:
            return False

    def _init_schema(self) -> None:
        c = self.db
        c.execute("""CREATE TABLE IF NOT EXISTS memories(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL, tags TEXT DEFAULT '', created_at REAL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session TEXT, role TEXT, content TEXT, created_at REAL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS profile(
            key TEXT PRIMARY KEY, value TEXT, updated_at REAL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS memory_vectors(
            memory_id INTEGER PRIMARY KEY, vector TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS memory_links(
            src INTEGER, dst INTEGER, relation TEXT DEFAULT 'related',
            weight REAL DEFAULT 1.0, PRIMARY KEY(src, dst, relation))""")
        if self._fts:
            c.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts
                USING fts5(content, tags, content='memories', content_rowid='id')""")
            c.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts
                USING fts5(content, content='messages', content_rowid='id')""")
        c.commit()

    # ── Memories ──
    def remember(self, content: str, tags: str = "") -> int:
        cur = self.db.execute(
            "INSERT INTO memories(content, tags, created_at) VALUES(?,?,?)",
            (content, tags, time.time()),
        )
        rid = cur.lastrowid
        if self._fts:
            self.db.execute("INSERT INTO memories_fts(rowid, content, tags) VALUES(?,?,?)",
                            (rid, content, tags))
        if self.embedder is not None:
            import json as _json
            vec = self.embedder.embed(content)
            self.db.execute("INSERT OR REPLACE INTO memory_vectors(memory_id, vector) VALUES(?,?)",
                            (rid, _json.dumps(vec)))
        self.db.commit()
        return rid

    def semantic_recall(self, query: str, limit: int = 5) -> list[Memory]:
        """Tìm theo độ tương đồng vector (cosine). Cần embedder."""
        if self.embedder is None or not (query or "").strip():
            return []
        import json as _json
        from .embeddings import cosine
        qv = self.embedder.embed(query)
        rows = self.db.execute(
            """SELECT m.id, m.content, m.tags, m.created_at, v.vector
               FROM memory_vectors v JOIN memories m ON m.id = v.memory_id""").fetchall()
        scored = []
        for r in rows:
            try:
                sim = cosine(qv, _json.loads(r["vector"]))
            except (ValueError, TypeError):
                continue
            scored.append(Memory(r["id"], r["content"], r["tags"], r["created_at"], sim))
        scored.sort(key=lambda m: m.score, reverse=True)
        return scored[:limit]

    def hybrid_recall(self, query: str, limit: int = 5) -> list[Memory]:
        """Kết hợp FTS5 (từ khóa) + semantic (vector); gộp & khử trùng theo id."""
        seen: dict[int, Memory] = {}
        for m in self.recall(query, limit=limit):
            seen[m.id] = m
        for m in self.semantic_recall(query, limit=limit):
            if m.id not in seen:
                seen[m.id] = m
        return list(seen.values())[:limit]

    def recall(self, query: str, limit: int = 5) -> list[Memory]:
        query = (query or "").strip()
        if not query:
            return []
        rows = []
        if self._fts:
            try:
                rows = self.db.execute(
                    """SELECT m.id, m.content, m.tags, m.created_at,
                              bm25(memories_fts) AS rank
                       FROM memories_fts JOIN memories m ON m.id = memories_fts.rowid
                       WHERE memories_fts MATCH ? ORDER BY rank LIMIT ?""",
                    (self._fts_query(query), limit),
                ).fetchall()
            except sqlite3.OperationalError:
                rows = []
        if not rows:  # fallback LIKE
            rows = self.db.execute(
                """SELECT id, content, tags, created_at, 0 AS rank FROM memories
                   WHERE content LIKE ? ORDER BY created_at DESC LIMIT ?""",
                (f"%{query}%", limit),
            ).fetchall()
        out = []
        for r in rows:
            score = -float(r["rank"]) if r["rank"] else 1.0
            out.append(Memory(r["id"], r["content"], r["tags"], r["created_at"], score))
        return out

    @staticmethod
    def _fts_query(q: str) -> str:
        # Bọc mỗi token thành tiền tố + OR để khoan dung lỗi gõ.
        toks = [t for t in "".join(ch if ch.isalnum() else " " for ch in q).split() if t]
        return " OR ".join(f'"{t}"*' for t in toks) or '""'

    def all_memories(self, limit: int = 100) -> list[Memory]:
        rows = self.db.execute(
            "SELECT id, content, tags, created_at FROM memories ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [Memory(r["id"], r["content"], r["tags"], r["created_at"]) for r in rows]

    # ── Graph / linking ──
    def link(self, src: int, dst: int, relation: str = "related", weight: float = 1.0) -> None:
        if src == dst:
            return
        self.db.execute(
            "INSERT OR REPLACE INTO memory_links(src, dst, relation, weight) VALUES(?,?,?,?)",
            (src, dst, relation, weight))
        # liên kết hai chiều cho 'related'
        if relation == "related":
            self.db.execute(
                "INSERT OR REPLACE INTO memory_links(src, dst, relation, weight) VALUES(?,?,?,?)",
                (dst, src, relation, weight))
        self.db.commit()

    def related(self, memory_id: int, limit: int = 5) -> list[Memory]:
        rows = self.db.execute(
            """SELECT m.id, m.content, m.tags, m.created_at, l.weight, l.relation
               FROM memory_links l JOIN memories m ON m.id = l.dst
               WHERE l.src = ? ORDER BY l.weight DESC LIMIT ?""",
            (memory_id, limit)).fetchall()
        out = []
        for r in rows:
            m = Memory(r["id"], r["content"], r["tags"], r["created_at"], r["weight"])
            out.append(m)
        return out

    def link_count(self) -> int:
        return self.db.execute("SELECT COUNT(*) c FROM memory_links").fetchone()["c"]

    # ── Messages (session) ──
    def log_message(self, session: str, role: str, content: str) -> None:
        cur = self.db.execute(
            "INSERT INTO messages(session, role, content, created_at) VALUES(?,?,?,?)",
            (session, role, content, time.time()),
        )
        if self._fts:
            self.db.execute("INSERT INTO messages_fts(rowid, content) VALUES(?,?)",
                            (cur.lastrowid, content))
        self.db.commit()

    def session_history(self, session: str, limit: int = 50) -> list[dict]:
        rows = self.db.execute(
            "SELECT role, content FROM messages WHERE session=? ORDER BY id DESC LIMIT ?",
            (session, limit),
        ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    def sessions(self, limit: int = 50) -> list[dict]:
        """Danh sách phiên gần đây: id, số tin, thời điểm cuối."""
        rows = self.db.execute(
            """SELECT session, COUNT(*) AS messages, MAX(created_at) AS last_ts
               FROM messages GROUP BY session ORDER BY last_ts DESC LIMIT ?""",
            (limit,)).fetchall()
        return [{"session": r["session"], "messages": r["messages"],
                 "last_ts": r["last_ts"]} for r in rows]

    def delete_session(self, session: str) -> int:
        cur = self.db.execute("DELETE FROM messages WHERE session=?", (session,))
        self.db.commit()
        return cur.rowcount

    def search_messages(self, query: str, limit: int = 10) -> list[dict]:
        if self._fts:
            try:
                rows = self.db.execute(
                    """SELECT m.session, m.role, m.content FROM messages_fts
                       JOIN messages m ON m.id = messages_fts.rowid
                       WHERE messages_fts MATCH ? ORDER BY bm25(messages_fts) LIMIT ?""",
                    (self._fts_query(query), limit),
                ).fetchall()
                return [dict(r) for r in rows]
            except sqlite3.OperationalError:
                pass
        rows = self.db.execute(
            "SELECT session, role, content FROM messages WHERE content LIKE ? LIMIT ?",
            (f"%{query}%", limit),
        ).fetchall()
        return [dict(r) for r in rows]

    # ── Profile ──
    def set_profile(self, key: str, value: str) -> None:
        self.db.execute(
            "INSERT INTO profile(key,value,updated_at) VALUES(?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, value, time.time()),
        )
        self.db.commit()

    def get_profile(self, key: str, default: str | None = None) -> str | None:
        r = self.db.execute("SELECT value FROM profile WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    def stats(self) -> dict:
        def count(t):
            return self.db.execute(f"SELECT COUNT(*) c FROM {t}").fetchone()["c"]
        return {
            "memories": count("memories"),
            "messages": count("messages"),
            "profile_keys": count("profile"),
            "fts5": self._fts,
        }

    def close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None
