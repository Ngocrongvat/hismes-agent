"""Multi-platform gateway — định tuyến tin nhắn giữa các nền tảng và agent."""

from .base import Channel, Gateway, InboundMessage

__all__ = ["Channel", "Gateway", "InboundMessage",
           "TelegramChannel", "DiscordChannel", "SlackChannel"]


def __getattr__(name):
    # Lazy import: không bắt buộc cấu hình kênh nào khi chỉ dùng gateway core
    if name == "TelegramChannel":
        from .telegram import TelegramChannel
        return TelegramChannel
    if name == "DiscordChannel":
        from .discord import DiscordChannel
        return DiscordChannel
    if name == "SlackChannel":
        from .slack import SlackChannel
        return SlackChannel
    raise AttributeError(name)
