"""Low-level connectors — WebSocket client (stdlib socket+ssl, RFC 6455)."""

from .ws import WebSocketClient

__all__ = ["WebSocketClient"]
