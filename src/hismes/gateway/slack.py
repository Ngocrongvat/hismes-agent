"""Slack channel adapter — Socket Mode (nhận) + Web API (gửi).

Cần 2 token: app-level (xapp-, bật Socket Mode) và bot (xoxb-).
Luồng: apps.connections.open → wss → nhận envelope events_api → ack envelope_id
→ xử lý event message → chat.postMessage gửi trả.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Callable

from .base import Channel, InboundMessage
from ..connectors.ws import WebSocketClient

API = "https://slack.com/api"


class SlackChannel(Channel):
    name = "slack"

    def __init__(self, app_token: str, bot_token: str):
        self.app_token = app_token
        self.bot_token = bot_token
        self.ws: WebSocketClient | None = None
        self._running = False
        self._bot_user: str | None = None
        # session = "slack:<channel>"
        self._channel_of_session: dict[str, str] = {}

    def _web(self, method: str, token: str, params: dict) -> dict:
        data = urllib.parse.urlencode(params).encode()
        req = urllib.request.Request(
            f"{API}/{method}", data=data,
            headers={"Authorization": f"Bearer {token}",
                     "Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode())

    def send(self, session: str, text: str) -> None:
        channel = self._channel_of_session.get(session)
        if not channel:
            return
        self._web("chat.postMessage", self.bot_token, {"channel": channel, "text": text or "…"})

    def poll(self, on_message: Callable[[InboundMessage], None]) -> None:
        self._running = True
        # Lấy bot user id để bỏ qua tin của chính bot
        auth = self._web("auth.test", self.bot_token, {})
        self._bot_user = auth.get("user_id")

        opened = self._web("apps.connections.open", self.app_token, {})
        wss_url = opened.get("url")
        if not wss_url:
            return
        ws = WebSocketClient(wss_url)
        ws.connect()
        self.ws = ws

        while self._running:
            try:
                env = ws.recv_json()
            except Exception:
                break
            if env is None:
                break
            etype = env.get("type")
            if etype in ("hello", "disconnect"):
                if etype == "disconnect":
                    break
                continue
            # Ack mọi envelope có id
            if env.get("envelope_id"):
                ws.send_json({"envelope_id": env["envelope_id"]})
            if etype != "events_api":
                continue
            event = env.get("payload", {}).get("event", {})
            if event.get("type") != "message" or event.get("subtype"):
                continue
            if event.get("user") == self._bot_user or event.get("bot_id"):
                continue
            text = event.get("text", "")
            channel = event.get("channel")
            if not text or not channel:
                continue
            session = f"slack:{channel}"
            self._channel_of_session[session] = channel
            on_message(InboundMessage(
                channel=self.name, user=str(event.get("user")),
                text=text, session=session,
            ))

    def stop(self) -> None:
        self._running = False
        if self.ws:
            self.ws.close()
