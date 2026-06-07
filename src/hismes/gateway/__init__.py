"""Multi-platform gateway — định tuyến tin nhắn giữa các nền tảng và agent."""

from .base import Channel, Gateway, InboundMessage

__all__ = ["Channel", "Gateway", "InboundMessage",
           "TelegramChannel", "DiscordChannel", "SlackChannel",
           "SignalChannel", "WhatsAppChannel"]

_LAZY = {
    "TelegramChannel": (".telegram", "TelegramChannel"),
    "DiscordChannel": (".discord", "DiscordChannel"),
    "SlackChannel": (".slack", "SlackChannel"),
    "SignalChannel": (".signal", "SignalChannel"),
    "WhatsAppChannel": (".whatsapp", "WhatsAppChannel"),
}


def __getattr__(name):
    # Lazy import: không bắt buộc cấu hình kênh nào khi chỉ dùng gateway core
    if name in _LAZY:
        import importlib
        mod, attr = _LAZY[name]
        return getattr(importlib.import_module(mod, __name__), attr)
    raise AttributeError(name)
