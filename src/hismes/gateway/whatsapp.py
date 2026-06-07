"""WhatsApp channel adapter — Meta Cloud API.

Khác các kênh khác (poll), WhatsApp dùng **webhook**: Meta gọi HTTPS endpoint
của bạn khi có tin. Adapter này chạy một HTTP server nhỏ (stdlib) để nhận webhook,
và gửi trả qua Graph API.

    WhatsAppChannel(phone_id="...", token="EAAB...", verify_token="mysecret", port=8081)

Đặt webhook URL trỏ tới máy bạn (qua reverse proxy/ngrok) đường dẫn /webhook,
verify token khớp verify_token. Production cần HTTPS công khai.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from .base import Channel, InboundMessage

GRAPH = "https://graph.facebook.com/v18.0"


class WhatsAppChannel(Channel):
    name = "whatsapp"

    def __init__(self, phone_id: str, token: str, verify_token: str,
                 host: str = "0.0.0.0", port: int = 8081):
        self.phone_id = phone_id
        self.token = token
        self.verify_token = verify_token
        self.host = host
        self.port = port
        self._httpd: ThreadingHTTPServer | None = None

    def send(self, session: str, text: str) -> None:
        # session = "whatsapp:<wa_id>"
        to = session.split(":", 1)[1] if ":" in session else session
        payload = {
            "messaging_product": "whatsapp", "to": to,
            "type": "text", "text": {"body": text or "…"},
        }
        req = urllib.request.Request(
            f"{GRAPH}/{self.phone_id}/messages", data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {self.token}",
                     "Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=15).read()
        except Exception:
            pass

    # Tách riêng để test được mà không cần mạng/HTTP server.
    def handle_webhook(self, body: dict, on_message: Callable[[InboundMessage], None]) -> int:
        count = 0
        for entry in body.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                for msg in value.get("messages", []):
                    if msg.get("type") != "text":
                        continue
                    text = msg.get("text", {}).get("body", "")
                    wa_id = msg.get("from")
                    if not text or not wa_id:
                        continue
                    on_message(InboundMessage(
                        channel=self.name, user=str(wa_id), text=text,
                        session=f"whatsapp:{wa_id}",
                    ))
                    count += 1
        return count

    def poll(self, on_message: Callable[[InboundMessage], None]) -> None:
        channel = self
        verify_token = self.verify_token

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):  # Meta xác minh webhook
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                if (qs.get("hub.mode", [""])[0] == "subscribe"
                        and qs.get("hub.verify_token", [""])[0] == verify_token):
                    challenge = qs.get("hub.challenge", [""])[0].encode()
                    self.send_response(200); self.end_headers(); self.wfile.write(challenge)
                else:
                    self.send_response(403); self.end_headers()

            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                try:
                    body = json.loads(self.rfile.read(length).decode() or "{}")
                    channel.handle_webhook(body, on_message)
                except (json.JSONDecodeError, ValueError):
                    pass
                self.send_response(200); self.end_headers()

        self._httpd = ThreadingHTTPServer((self.host, self.port), Handler)
        self._httpd.serve_forever()

    def stop(self) -> None:
        if self._httpd:
            self._httpd.shutdown()
