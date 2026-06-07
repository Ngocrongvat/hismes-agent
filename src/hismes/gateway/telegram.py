"""Telegram channel adapter — Bot API qua long-polling (urllib, zero-dep).

Dùng: tạo bot với @BotFather, lấy token, rồi:

    from hismes.gateway import Gateway
    from hismes.gateway.telegram import TelegramChannel
    gw = Gateway(agent)
    gw.register(TelegramChannel(token="123:ABC"))
    gw.start()   # mỗi channel poll trên thread riêng
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from typing import Callable

from .base import Channel, InboundMessage


class TelegramChannel(Channel):
    name = "telegram"

    def __init__(self, token: str, poll_timeout: int = 30):
        self.token = token
        self.poll_timeout = poll_timeout
        self.base = f"https://api.telegram.org/bot{token}"
        self._offset = 0
        self._running = False
        # session = "telegram:<chat_id>" → nhớ chat_id để gửi trả
        self._chat_of_session: dict[str, int] = {}

    # ── API thấp ──
    def _api(self, method: str, params: dict) -> dict:
        data = urllib.parse.urlencode(params).encode()
        req = urllib.request.Request(f"{self.base}/{method}", data=data)
        with urllib.request.urlopen(req, timeout=self.poll_timeout + 10) as r:
            return json.loads(r.read().decode())

    def send(self, session: str, text: str) -> None:
        chat_id = self._chat_of_session.get(session)
        if chat_id is None:
            return
        # Telegram giới hạn 4096 ký tự/tin
        for i in range(0, len(text) or 1, 4000):
            self._api("sendMessage", {"chat_id": chat_id, "text": text[i:i + 4000] or "…"})

    def poll(self, on_message: Callable[[InboundMessage], None]) -> None:
        self._running = True
        while self._running:
            try:
                resp = self._api("getUpdates", {
                    "offset": self._offset, "timeout": self.poll_timeout,
                })
            except Exception:
                time.sleep(3)
                continue
            for upd in resp.get("result", []):
                self._offset = upd["update_id"] + 1
                msg = upd.get("message") or upd.get("edited_message")
                if not msg or "text" not in msg:
                    continue
                chat_id = msg["chat"]["id"]
                user = str(msg["from"].get("username") or msg["from"].get("id"))
                session = f"telegram:{chat_id}"
                self._chat_of_session[session] = chat_id
                on_message(InboundMessage(
                    channel=self.name, user=user, text=msg["text"], session=session,
                ))

    def stop(self) -> None:
        self._running = False
