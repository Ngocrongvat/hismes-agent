"""Memory graph — tự liên kết memory tương đồng và duyệt quan hệ.

auto_link(): với một memory mới, tìm láng giềng ngữ nghĩa gần nhất (semantic_recall)
và tạo liên kết 'related' có trọng số = độ tương đồng, nếu vượt ngưỡng. Tạo nên một
mạng lưới giúp truy hồi theo ngữ cảnh (gần với dialectic/associative memory).
"""

from __future__ import annotations


class MemoryGraph:
    def __init__(self, store, threshold: float = 0.55):
        self.store = store
        self.threshold = threshold

    def auto_link(self, memory_id: int, content: str, max_links: int = 3) -> int:
        if self.store.embedder is None:
            return 0
        neighbors = self.store.semantic_recall(content, limit=max_links + 1)
        n = 0
        for m in neighbors:
            if m.id == memory_id:
                continue
            if m.score >= self.threshold:
                self.store.link(memory_id, m.id, relation="related", weight=round(m.score, 3))
                n += 1
            if n >= max_links:
                break
        return n


def register_graph_tools(registry, store) -> None:
    from ..tools.registry import Tool

    graph = MemoryGraph(store)

    def remember_linked(content: str, tags: str = "") -> dict:
        rid = store.remember(content, tags)
        links = graph.auto_link(rid, content)
        return {"id": rid, "auto_links": links}

    def related_memories(memory_id: int, limit: int = 5) -> dict:
        return {"related": [{"id": m.id, "content": m.content, "weight": m.score}
                            for m in store.related(memory_id, limit)]}

    registry.add(Tool(
        "remember_linked",
        "Lưu memory và tự liên kết với các memory tương đồng (xây mạng tri thức).",
        {"type": "object",
         "properties": {"content": {"type": "string"}, "tags": {"type": "string"}},
         "required": ["content"]}, remember_linked))
    registry.add(Tool(
        "related_memories", "Lấy các memory liên quan tới một memory theo id.",
        {"type": "object",
         "properties": {"memory_id": {"type": "integer"}, "limit": {"type": "integer"}},
         "required": ["memory_id"]}, related_memories))
