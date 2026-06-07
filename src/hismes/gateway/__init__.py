"""Multi-platform gateway — định tuyến tin nhắn giữa các nền tảng và agent."""

from .base import Channel, Gateway, InboundMessage

__all__ = ["Channel", "Gateway", "InboundMessage", "TelegramChannel"]


def __getattr__(name):
    # Lazy import: không bắt buộc cấu hình Telegram khi chỉ dùng gateway core
    if name == "TelegramChannel":
        from .telegram import TelegramChannel
        return TelegramChannel
    raise AttributeError(name)
