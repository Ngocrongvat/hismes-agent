"""Discord channel adapter — Gateway WebSocket (nhận) + REST API (gửi).

Zero-dep: dùng WebSocketClient stdlib. Luồng Discord Gateway:
  HELLO(10) → IDENTIFY(2) → heartbeat(1) định kỳ → dispatch MESSAGE_CREATE.
Gửi trả lời qua REST POST /channels/{id}/messages.

Cần bật intent MESSAGE CONTENT trong Developer Portal của bot.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from typing import Callable

from .base import Channel, InboundMessage
from ..connectors.ws import WebSocketClient

API = "https://discord.com/api/v10"
# GUILD_MESSAGES(1<<9) | DIRECT_MESSAGES(1<<12) | MESSAGE_CONTENT(1<<15)
INTENTS = (1 << 9) | (1 << 12) | (1 << 15)


class DiscordChannel(Channel):
    name = "discord"

    def __init__(self, token: str):
        self.token = token
        self.ws: WebSocketClient | None = None
        self._seq = None
        self._hb_interval = 41.25
        self._running = False
        self._bot_id: str | None = None
        # session = "discord:<channel_id>"
        self._channel_of_session: dict[str, str] = {}

    # ── REST gửi ──
    def send(self, session: str, text: str) -> None:
        channel_id = self._channel_of_session.get(session)
        if not channel_id:
            return
        for i in range(0, len(text) or 1, 1900):
            body = json.dumps({"content": text[i:i + 1900] or "…"}).encode()
            req = urllib.request.Request(
                f"{API}/channels/{channel_id}/messages", data=body,
                headers={"Authorization": f"Bot {self.token}",
                         "Content-Type": "application/json",
                         "User-Agent": "Hismes (https://github.com, 0.1)"},
            )
            try:
                urllib.request.urlopen(req, timeout=15).read()
            except Exception:
                pass

    # ── Heartbeat nền ──
    def _heartbeat_loop(self):
        while self._running and self.ws:
            time.sleep(self._hb_interval)
            try:
                self.ws.send_json({"op": 1, "d": self._seq})
            except Exception:
                break

    # ── Gateway WS nhận ──
    def poll(self, on_message: Callable[[InboundMessage], None]) -> None:
        self._running = True
        ws = WebSocketClient("wss://gateway.discord.gg/?v=10&encoding=json")
        ws.connect()
        self.ws = ws

        hello = ws.recv_json()
        if hello and hello.get("op") == 10:
            self._hb_interval = hello["d"]["heartbeat_interval"] / 1000.0
        ws.send_json({
            "op": 2,
            "d": {"token": self.token, "intents": INTENTS,
                  "properties": {"os": "linux", "browser": "hismes", "device": "hismes"}},
        })
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()

        while self._running:
            try:
                evt = ws.recv_json()
            except Exception:
                break
            if evt is None:
                break
            if evt.get("s") is not None:
                self._seq = evt["s"]
            if evt.get("op") != 0:
                continue
            t, d = evt.get("t"), evt.get("d", {})
            if t == "READY":
                self._bot_id = d.get("user", {}).get("id")
            elif t == "MESSAGE_CREATE":
                author = d.get("author", {})
                if author.get("bot") or author.get("id") == self._bot_id:
                    continue  # bỏ qua tin của chính bot
                content = d.get("content", "")
                if not content:
                    continue
                channel_id = d.get("channel_id")
                session = f"discord:{channel_id}"
                self._channel_of_session[session] = channel_id
                on_message(InboundMessage(
                    channel=self.name,
                    user=str(author.get("username") or author.get("id")),
                    text=content, session=session,
                ))

    def stop(self) -> None:
        self._running = False
        if self.ws:
            self.ws.close()
