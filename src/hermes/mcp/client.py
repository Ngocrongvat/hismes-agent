"""MCP client tối giản qua stdio (JSON-RPC 2.0).

Khởi chạy một MCP server (lệnh con), bắt tay initialize, liệt kê tools, và
đăng ký chúng vào ToolRegistry của agent. Không phụ thuộc ngoài.
"""

from __future__ import annotations

import json
import subprocess
import threading
import queue

from ..tools.registry import Tool, ToolRegistry


class MCPClient:
    def __init__(self, command: list[str]):
        self.command = command
        self.proc: subprocess.Popen | None = None
        self._id = 0
        self._q: queue.Queue = queue.Queue()

    def _next_id(self) -> int:
        self._id += 1
        return self._id

    def start(self) -> None:
        self.proc = subprocess.Popen(
            self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )
        threading.Thread(target=self._reader, daemon=True).start()
        self._request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "hermes-agent", "version": "0.1.0"},
        })
        self._notify("notifications/initialized", {})

    def _reader(self) -> None:
        assert self.proc and self.proc.stdout
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                self._q.put(json.loads(line))
            except json.JSONDecodeError:
                continue  # bỏ qua dòng log non-JSON

    def _send(self, obj: dict) -> None:
        assert self.proc and self.proc.stdin
        self.proc.stdin.write(json.dumps(obj) + "\n")
        self.proc.stdin.flush()

    def _notify(self, method: str, params: dict) -> None:
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def _request(self, method: str, params: dict, timeout: float = 15.0) -> dict:
        rid = self._next_id()
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        try:
            while True:
                msg = self._q.get(timeout=timeout)
                if msg.get("id") == rid:
                    return msg.get("result", {})
        except queue.Empty:
            return {"error": "timeout"}

    def list_tools(self) -> list[dict]:
        return self._request("tools/list", {}).get("tools", [])

    def register_into(self, registry: ToolRegistry, prefix: str = "mcp_") -> int:
        count = 0
        for spec in self.list_tools():
            name = spec.get("name", "")
            if not name:
                continue
            full = f"{prefix}{name}"

            def make_handler(tool_name):
                def handler(**kwargs):
                    return self._request("tools/call",
                                         {"name": tool_name, "arguments": kwargs})
                return handler

            registry.add(Tool(
                name=full,
                description=spec.get("description", f"MCP tool {name}"),
                parameters=spec.get("inputSchema", {"type": "object", "properties": {}}),
                handler=make_handler(name),
                dangerous=True,  # tool ngoài → mặc định xin phép
            ))
            count += 1
        return count

    def stop(self) -> None:
        if self.proc:
            self.proc.terminate()
