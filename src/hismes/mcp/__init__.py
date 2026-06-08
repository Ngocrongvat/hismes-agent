"""MCP (Model Context Protocol) — client (nạp tool ngoài) + server (expose tool)."""

from .client import MCPClient
from .server import handle_request, serve_stdio

__all__ = ["MCPClient", "handle_request", "serve_stdio"]
