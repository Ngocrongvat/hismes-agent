"""Khung gateway đa nền tảng.

Mỗi Channel là một adapter (Telegram/Discord/Slack/CLI...). Gateway nhận
InboundMessage từ các channel, đẩy vào Agent, rồi gửi trả lời về đúng channel.

Bản nền tảng cung cấp interface + CLIChannel để chứng minh luồng end-to-end.
Các adapter mạng (Telegram...) kế thừa Channel và cài poll()/send().
"""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable


@dataclass
class InboundMessage:
    channel: str
    user: str
    text: str
    session: str          # khóa phiên (thường = channel:user)


class Channel(ABC):
    name: str = "base"

    @abstractmethod
    def send(self, session: str, text: str) -> None:
        ...

    @abstractmethod
    def poll(self, on_message: Callable[[InboundMessage], None]) -> None:
        """Chạy vòng lặp nhận tin (blocking). Gọi on_message cho mỗi tin."""
        ...


class Gateway:
    def __init__(self, agent) -> None:
        self.agent = agent
        self.channels: dict[str, Channel] = {}
        self._threads: list[threading.Thread] = []

    def register(self, channel: Channel) -> None:
        self.channels[channel.name] = channel

    def _handle(self, msg: InboundMessage) -> None:
        reply = self.agent.chat(msg.text, session=msg.session)
        ch = self.channels.get(msg.channel)
        if ch:
            ch.send(msg.session, reply)

    def start(self) -> None:
        """Khởi động poll cho mọi channel trên thread riêng."""
        for ch in self.channels.values():
            t = threading.Thread(target=ch.poll, args=(self._handle,), daemon=True)
            t.start()
            self._threads.append(t)

    def stats(self) -> dict:
        return {"channels": list(self.channels)}
