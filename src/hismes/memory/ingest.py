"""RAG ingest — chia nhỏ tài liệu thành chunk và lưu vào memory (FTS5).

Chunk theo đoạn/câu, gộp tới ~`chunk_size` ký tự, lưu mỗi chunk như một memory
với tag nguồn. recall() (FTS5/BM25) sẽ tìm lại được — đây chính là phần retrieval
của RAG.
"""

from __future__ import annotations

import re
from pathlib import Path


def chunk_text(text: str, chunk_size: int = 600, overlap: int = 80) -> list[str]:
    text = re.sub(r"[ \t]+", " ", text or "").strip()
    if not text:
        return []
    # Tách theo đoạn trước, rồi gộp lại tới chunk_size.
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    cur = ""
    for p in paras:
        if len(cur) + len(p) + 1 <= chunk_size:
            cur = f"{cur}\n{p}".strip()
        else:
            if cur:
                chunks.append(cur)
            # Đoạn quá dài → cắt cứng theo câu/độ dài
            if len(p) > chunk_size:
                for i in range(0, len(p), chunk_size - overlap):
                    chunks.append(p[i:i + chunk_size])
                cur = ""
            else:
                cur = p
    if cur:
        chunks.append(cur)
    return chunks


class Ingestor:
    def __init__(self, store):
        self.store = store

    def ingest_text(self, text: str, source: str = "doc", chunk_size: int = 600) -> dict:
        chunks = chunk_text(text, chunk_size=chunk_size)
        ids = []
        tag = f"ingest,{source}"
        for ch in chunks:
            ids.append(self.store.remember(ch, tags=tag))
        return {"source": source, "chunks": len(ids), "ids": ids}

    def ingest_file(self, path: str, chunk_size: int = 600) -> dict:
        p = Path(path)
        if not p.exists():
            return {"error": f"không tìm thấy file: {path}"}
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            return {"error": str(e)}
        return self.ingest_text(text, source=p.name, chunk_size=chunk_size)


def register_ingest_tools(registry, store) -> None:
    from ..tools.registry import Tool

    ing = Ingestor(store)

    registry.add(Tool(
        "ingest_text", "Nạp một đoạn văn bản dài vào bộ nhớ (chia chunk) để truy hồi sau (RAG).",
        {"type": "object",
         "properties": {"text": {"type": "string"}, "source": {"type": "string"}},
         "required": ["text"]},
        lambda text, source="doc": ing.ingest_text(text, source),
    ))
    registry.add(Tool(
        "ingest_file", "Nạp nội dung một file văn bản vào bộ nhớ (RAG).",
        {"type": "object", "properties": {"path": {"type": "string"}},
         "required": ["path"]},
        lambda path: ing.ingest_file(path), dangerous=True,
    ))
