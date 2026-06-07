"""Smart tool selection — chỉ gửi tập tool liên quan cho LLM thay vì toàn bộ.

Với 75+ tool, gửi hết schema mỗi lượt rất tốn token. Thay vào đó: luôn gồm bộ
CORE + các tool liên quan tới câu hỏi (token overlap), kèm meta-tool
`search_capabilities` để model tự khám phá thêm khi cần.
"""

from __future__ import annotations

# Tool lõi luôn được gửi (đủ để xử lý phần lớn yêu cầu + khám phá thêm)
CORE_TOOLS = {
    "remember", "recall", "now", "calculate",
    "read_file", "write_file", "list_dir", "shell", "http_get",
    "search_capabilities", "plan_and_execute", "spawn_subagents",
    "browser_fetch", "web_search",
}


def register_search_capabilities(agent) -> None:
    from ..tools.registry import Tool

    def search_capabilities(query: str, limit: int = 10) -> dict:
        return {"capabilities": agent.tools.search(query, limit=limit)}

    agent.tools.add(Tool(
        "search_capabilities",
        "Tìm các tool/khả năng khác theo từ khóa (dùng khi cần công cụ chưa có sẵn).",
        {"type": "object", "properties": {"query": {"type": "string"},
         "limit": {"type": "integer"}}, "required": ["query"]},
        search_capabilities))


def select_tool_schemas(agent, user_input: str) -> list[dict]:
    """Trả schema tool đã chọn lọc; gửi tất cả nếu tổng số nhỏ hoặc tắt giới hạn."""
    cap = getattr(agent.config, "max_tools_per_call", 24)
    total = len(agent.tools)
    if not cap or total <= cap:
        return agent.tools.schemas()
    names = agent.tools.select(user_input, limit=cap, always=agent._core_tools)
    return agent.tools.schemas(only=names)
