"""Signal channel adapter — qua signal-cli-rest-api (poll mode).

Yêu cầu chạy sẵn daemon signal-cli-rest-api (Docker bbernhard/signal-cli-rest-api)
và đã đăng ký số điện thoại. Nhận: GET /v1/receive/{number}. Gửi: POST /v2/send.

    SignalChannel(base_url="http://localhost:8080", number="+84...")
"""

from __future__ import annotations

import json
import time
import urllib.request
from typing import Callable

from .base import Channel, InboundMessage


class SignalChannel(Channel):
    name = "signal"

    def __init__(self, base_url: str, number: str, poll_interval: float = 2.0):
        self.base = base_url.rstrip("/")
        self.number = number
        self.poll_interval = poll_interval
        self._running = False

    def _post(self, path: str, payload: dict) -> dict:
        req = urllib.request.Request(
            f"{self.base}{path}", data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode()
            return json.loads(body) if body else {}

    def send(self, session: str, text: str) -> None:
        # session = "signal:<recipient>"
        recipient = session.split(":", 1)[1] if ":" in session else session
        self._post("/v2/send", {
            "number": self.number, "recipients": [recipient], "message": text or "…",
        })

    def poll(self, on_message: Callable[[InboundMessage], None]) -> None:
        self._running = True
        url = f"{self.base}/v1/receive/{urllib.request.quote(self.number)}"
        while self._running:
            try:
                with urllib.request.urlopen(url, timeout=35) as r:
                    items = json.loads(r.read().decode() or "[]")
            except Exception:
                time.sleep(self.poll_interval)
                continue
            for item in items:
                env = item.get("envelope", {})
                msg = env.get("dataMessage") or {}
                text = msg.get("message")
                source = env.get("source") or env.get("sourceNumber")
                if not text or not source:
                    continue
                session = f"signal:{source}"
                on_message(InboundMessage(
                    channel=self.name, user=str(source), text=text, session=session,
                ))
            time.sleep(self.poll_interval)

    def stop(self) -> None:
        self._running = False
