"""WebSocket client tối giản theo RFC 6455 — chỉ dùng stdlib (socket + ssl).

Đủ cho Discord Gateway và Slack Socket Mode: handshake HTTP Upgrade, gửi/nhận
text frame, masking phía client, xử lý ping/pong và close. Không phụ thuộc ngoài.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import socket
import ssl
import struct
import urllib.parse

_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

OP_CONT, OP_TEXT, OP_BIN, OP_CLOSE, OP_PING, OP_PONG = 0x0, 0x1, 0x2, 0x8, 0x9, 0xA


def accept_key(client_key: str) -> str:
    """Tính giá trị Sec-WebSocket-Accept (dùng cho test vector RFC)."""
    digest = hashlib.sha1((client_key + _GUID).encode()).digest()
    return base64.b64encode(digest).decode()


class WebSocketClient:
    def __init__(self, url: str, headers: dict | None = None, timeout: float = 30.0):
        self.url = url
        self.headers = headers or {}
        self.timeout = timeout
        self.sock: socket.socket | None = None
        self._buf = b""

    # ── Kết nối + handshake ──
    def connect(self) -> None:
        u = urllib.parse.urlparse(self.url)
        secure = u.scheme in ("wss", "https")
        host = u.hostname
        port = u.port or (443 if secure else 80)
        path = u.path or "/"
        if u.query:
            path += "?" + u.query

        raw = socket.create_connection((host, port), timeout=self.timeout)
        if secure:
            ctx = ssl.create_default_context()
            raw = ctx.wrap_socket(raw, server_hostname=host)
        self.sock = raw

        key = base64.b64encode(os.urandom(16)).decode()
        lines = [
            f"GET {path} HTTP/1.1",
            f"Host: {host}",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Key: {key}",
            "Sec-WebSocket-Version: 13",
        ]
        for k, v in self.headers.items():
            lines.append(f"{k}: {v}")
        self.sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())

        # Đọc header phản hồi
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(1024)
            if not chunk:
                raise ConnectionError("handshake thất bại")
            resp += chunk
        if b" 101 " not in resp.split(b"\r\n", 1)[0]:
            raise ConnectionError(f"handshake không 101: {resp[:80]!r}")
        self._buf = resp.split(b"\r\n\r\n", 1)[1]

    # ── Gửi ──
    def send_text(self, data: str) -> None:
        self._send_frame(OP_TEXT, data.encode())

    def send_json(self, obj) -> None:
        self.send_text(json.dumps(obj))

    def _send_frame(self, opcode: int, payload: bytes) -> None:
        assert self.sock
        b1 = 0x80 | opcode
        ln = len(payload)
        header = bytearray([b1])
        mask_bit = 0x80
        if ln < 126:
            header.append(mask_bit | ln)
        elif ln < 65536:
            header.append(mask_bit | 126)
            header += struct.pack(">H", ln)
        else:
            header.append(mask_bit | 127)
            header += struct.pack(">Q", ln)
        mask = os.urandom(4)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    # ── Nhận ──
    def _recv_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            assert self.sock
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("kết nối đóng")
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def recv(self) -> tuple[int, bytes]:
        """Trả về (opcode, payload). Tự trả lời ping. Bỏ qua mask phía server."""
        b0, b1 = self._recv_exact(2)
        opcode = b0 & 0x0F
        masked = b1 & 0x80
        ln = b1 & 0x7F
        if ln == 126:
            ln = struct.unpack(">H", self._recv_exact(2))[0]
        elif ln == 127:
            ln = struct.unpack(">Q", self._recv_exact(8))[0]
        mask = self._recv_exact(4) if masked else b""
        payload = self._recv_exact(ln)
        if masked:
            payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        if opcode == OP_PING:
            self._send_frame(OP_PONG, payload)
            return self.recv()
        return opcode, payload

    def recv_json(self):
        opcode, payload = self.recv()
        if opcode == OP_CLOSE:
            return None
        if opcode == OP_TEXT:
            try:
                return json.loads(payload.decode())
            except json.JSONDecodeError:
                return None
        return self.recv_json()

    def close(self) -> None:
        try:
            if self.sock:
                self._send_frame(OP_CLOSE, b"")
                self.sock.close()
        except OSError:
            pass
        self.sock = None
