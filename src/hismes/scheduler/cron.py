"""Bộ lập lịch tối giản: chạy callback theo chu kỳ (giây) trên thread nền.

Không phụ thuộc ngoài. Hỗ trợ **persistence** job ra JSON: mỗi job có thể kèm
một `spec` (dict JSON-serializable) để lưu/khôi phục; callback được dựng lại lúc
load qua một resolver(spec) → action.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable


@dataclass
class Job:
    name: str
    interval: float                 # giây
    action: Callable[[], None]
    last_run: float = 0.0
    runs: int = 0
    enabled: bool = True
    spec: dict | None = None        # mô tả JSON để persist (vd {"prompt": "..."})


class Scheduler:
    def __init__(self, store_path: str | None = None,
                 action_resolver: Callable[[dict], Callable[[], None]] | None = None) -> None:
        self._jobs: dict[str, Job] = {}
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._store = Path(store_path) if store_path else None
        self._resolver = action_resolver

    def add(self, name: str, interval: float, action: Callable[[], None],
            spec: dict | None = None, persist: bool = True) -> Job:
        job = Job(name=name, interval=interval, action=action, spec=spec)
        with self._lock:
            self._jobs[name] = job
        if persist:
            self._save()
        return job

    def remove(self, name: str) -> None:
        with self._lock:
            self._jobs.pop(name, None)
        self._save()

    def list(self) -> list[dict]:
        with self._lock:
            return [{"name": j.name, "interval": j.interval, "runs": j.runs,
                     "enabled": j.enabled, "spec": j.spec} for j in self._jobs.values()]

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

    # ── Persistence ──
    def _save(self) -> None:
        if not self._store:
            return
        with self._lock:
            data = [{"name": j.name, "interval": j.interval, "enabled": j.enabled,
                     "spec": j.spec} for j in self._jobs.values() if j.spec is not None]
        self._store.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._store.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self._store)

    def load(self) -> int:
        """Khôi phục job từ đĩa. Cần action_resolver để dựng lại callback."""
        if not self._store or not self._store.exists() or not self._resolver:
            return 0
        try:
            data = json.loads(self._store.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return 0
        n = 0
        for item in data:
            spec = item.get("spec")
            if spec is None:
                continue
            action = self._resolver(spec)
            job = Job(name=item["name"], interval=item["interval"], action=action,
                      enabled=item.get("enabled", True), spec=spec)
            with self._lock:
                self._jobs[job.name] = job
            n += 1
        return n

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
