"""MCP server — expose tool của Hismes ra ngoài qua JSON-RPC 2.0 (stdio).

Cho phép agent/Claude khác dùng 223 tool của Hismes như MCP server. Bổ sung cho
MCP client sẵn có → Hismes vừa là client vừa là server (ngang Hermes).

Handler thuần (handle_request) tách khỏi vòng lặp stdio để test offline.
"""

from __future__ import annotations

import json
import sys

PROTOCOL_VERSION = "2024-11-05"


def _tool_specs(agent) -> list[dict]:
    specs = []
    for name in agent.tools.names():
        t = agent.tools.get(name)
        specs.append({"name": name, "description": t.description,
                      "inputSchema": t.parameters})
    return specs


def handle_request(agent, req: dict) -> dict | None:
    """Xử lý một message JSON-RPC. Trả về response (hoặc None với notification)."""
    method = req.get("method")
    rid = req.get("id")
    params = req.get("params", {})

    def ok(result):
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def err(code, message):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok({
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "hismes-agent", "version": _version()},
        })
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": _tool_specs(agent)})
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments", {}) or {}
        tool = agent.tools.get(name)
        if tool is None:
            return err(-32602, f"unknown tool: {name}")
        result = agent.tools.call(name, args)
        is_error = isinstance(result, dict) and "error" in result
        return ok({
            "content": [{"type": "text",
                         "text": json.dumps(result, ensure_ascii=False)}],
            "isError": is_error,
        })
    if rid is None:
        return None   # notification không rõ → bỏ qua
    return err(-32601, f"method not found: {method}")


def _version() -> str:
    try:
        from .. import __version__
        return __version__
    except Exception:
        return "0.0.0"


def serve_stdio(agent) -> None:
    """Vòng lặp đọc JSON-RPC theo dòng từ stdin, ghi response ra stdout."""
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_request(agent, req)
        if resp is not None:
            out.write(json.dumps(resp, ensure_ascii=False) + "\n")
            out.flush()
