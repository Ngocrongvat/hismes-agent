"""Plugin mẫu — minh họa cách thêm tool từ bên ngoài.

Cách 1: dùng decorator @tool. Cách 2: hàm register(registry, agent).
"""

from hismes.tools.registry import tool, Tool


@tool("reverse_text", "Đảo ngược một chuỗi ký tự.",
      {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]})
def reverse_text(text: str) -> dict:
    return {"reversed": text[::-1]}


def register(registry, agent):
    registry.add(Tool(
        "word_count", "Đếm số từ trong một đoạn văn bản.",
        {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
        lambda text: {"words": len((text or "").split())},
    ))
