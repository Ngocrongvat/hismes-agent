"""Bộ lập lịch tối giản: chạy callback theo chu kỳ (giây) trên thread nền.

Không phụ thuộc ngoài. Hỗ trợ persistence danh sách job (mô tả) ra JSON để
hiển thị; callback gắn lúc runtime.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class Job:
    name: str
    interval: float                 # giây
    action: Callable[[], None]
    last_run: float = 0.0
    runs: int = 0
    enabled: bool = True


class Scheduler:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()

    def add(self, name: str, interval: float, action: Callable[[], None]) -> Job:
        job = Job(name=name, interval=interval, action=action)
        with self._lock:
            self._jobs[name] = job
        return job

    def remove(self, name: str) -> None:
        with self._lock:
            self._jobs.pop(name, None)

    def list(self) -> list[dict]:
        with self._lock:
            return [{"name": j.name, "interval": j.interval, "runs": j.runs,
                     "enabled": j.enabled} for j in self._jobs.values()]

    def tick(self) -> int:
        """Chạy các job đến hạn; trả về số job đã chạy."""
        ran = 0
        now = time.time()
        with self._lock:
            jobs = list(self._jobs.values())
        for j in jobs:
            if j.enabled and now - j.last_run >= j.interval:
                try:
                    j.action()
                except Exception:
                    pass
                j.last_run = now
                j.runs += 1
                ran += 1
        return ran

    def start(self, poll: float = 1.0) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()

        def loop():
            while not self._stop.is_set():
                self.tick()
                self._stop.wait(poll)

        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
