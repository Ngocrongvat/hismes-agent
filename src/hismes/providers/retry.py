"""RetryProvider — bọc một provider để chịu lỗi tạm thời + giới hạn tốc độ.

- Retry với backoff lũy thừa khi gặp lỗi 429 (rate limit) / 5xx / lỗi mạng.
- Rate limit phía client: đảm bảo khoảng cách tối thiểu giữa các lần gọi.

Trong suốt với agent loop: giữ nguyên giao diện chat()/stream().
"""

from __future__ import annotations

import threading
import time

from .base import LLMProvider, ChatResult

_TRANSIENT = ("429", "500", "502", "503", "504", "timed out", "timeout",
              "temporarily", "connection")


def _is_transient(err: Exception) -> bool:
    s = str(err).lower()
    return any(t in s for t in _TRANSIENT)


class RetryProvider(LLMProvider):
    def __init__(self, inner: LLMProvider, max_retries: int = 3,
                 base_delay: float = 0.5, min_interval: float = 0.0,
                 sleep=time.sleep):
        self.inner = inner
        self.name = f"retry({inner.name})"
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.min_interval = min_interval
        self._sleep = sleep
        self._lock = threading.Lock()
        self._last_call = 0.0

    @property
    def available(self) -> bool:
        return self.inner.available

    def _throttle(self) -> None:
        if self.min_interval <= 0:
            return
        with self._lock:
            wait = self.min_interval - (time.time() - self._last_call)
            if wait > 0:
                self._sleep(wait)
            self._last_call = time.time()

    def _retrying(self, fn):
        attempt = 0
        while True:
            self._throttle()
            try:
                return fn()
            except Exception as e:
                attempt += 1
                if attempt > self.max_retries or not _is_transient(e):
                    raise
                self._sleep(self.base_delay * (2 ** (attempt - 1)))

    def chat(self, messages, tools=None, model=None, temperature=0.7) -> ChatResult:
        return self._retrying(
            lambda: self.inner.chat(messages, tools=tools, model=model, temperature=temperature))

    def stream(self, messages, tools=None, model=None, temperature=0.7):
        # Stream: chỉ retry ở pha thiết lập (lần gọi đầu); nếu đã phát token thì không retry.
        gen = self._retrying(
            lambda: self.inner.stream(messages, tools=tools, model=model, temperature=temperature))
        yield from gen
