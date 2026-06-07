"""Backend thực thi lệnh: Local, SSH, và interface cho serverless (Modal/Daytona).

Trừu tượng giống Hermes (Docker/SSH/Singularity/Modal/Daytona/local). Bản này hiện
thực Local (subprocess) và SSH (qua ssh client); Modal/Daytona là adapter sẽ dùng
SDK tương ứng khi cài — nếu chưa có thì báo rõ.
"""

from __future__ import annotations

import shlex
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ExecResult:
    code: int
    stdout: str
    stderr: str
    backend: str

    def to_dict(self) -> dict:
        return {"code": self.code, "stdout": self.stdout[:8000],
                "stderr": self.stderr[:4000], "backend": self.backend}


class ExecutionBackend(ABC):
    name = "base"

    @abstractmethod
    def run(self, command: str, timeout: float = 60) -> ExecResult:
        ...


class LocalBackend(ExecutionBackend):
    name = "local"

    def __init__(self, cwd: str | None = None):
        self.cwd = cwd

    def run(self, command: str, timeout: float = 60) -> ExecResult:
        p = subprocess.run(command, shell=True, capture_output=True, text=True,
                           timeout=timeout, cwd=self.cwd)
        return ExecResult(p.returncode, p.stdout, p.stderr, self.name)


class SSHBackend(ExecutionBackend):
    name = "ssh"

    def __init__(self, host: str, user: str | None = None, port: int = 22,
                 key: str | None = None):
        self.host = host
        self.user = user
        self.port = port
        self.key = key

    def _ssh_cmd(self, command: str) -> list[str]:
        target = f"{self.user}@{self.host}" if self.user else self.host
        cmd = ["ssh", "-p", str(self.port), "-o", "BatchMode=yes",
               "-o", "StrictHostKeyChecking=accept-new"]
        if self.key:
            cmd += ["-i", self.key]
        cmd += [target, command]
        return cmd

    def run(self, command: str, timeout: float = 60) -> ExecResult:
        p = subprocess.run(self._ssh_cmd(command), capture_output=True, text=True,
                           timeout=timeout)
        return ExecResult(p.returncode, p.stdout, p.stderr, self.name)


class _SDKBackend(ExecutionBackend):
    """Serverless backend cần SDK ngoài; báo lỗi rõ nếu chưa cài."""
    sdk_module = ""

    def run(self, command: str, timeout: float = 60) -> ExecResult:
        try:
            __import__(self.sdk_module)
        except ImportError:
            return ExecResult(127, "", f"backend '{self.name}' cần cài '{self.sdk_module}'",
                              self.name)
        # Khi có SDK: người dùng cấu hình app/sandbox cụ thể. Khung sẵn sàng mở rộng.
        return ExecResult(0, "", f"backend '{self.name}' đã sẵn SDK; cần cấu hình app",
                          self.name)


class ModalBackend(_SDKBackend):
    name = "modal"
    sdk_module = "modal"


class DaytonaBackend(_SDKBackend):
    name = "daytona"
    sdk_module = "daytona_sdk"


_BACKENDS = {b.name: b for b in (LocalBackend, SSHBackend, ModalBackend, DaytonaBackend)}


def get_backend(name: str, **kwargs) -> ExecutionBackend:
    cls = _BACKENDS.get(name, LocalBackend)
    return cls(**kwargs)


def register_exec_tool(registry) -> None:
    from ..tools.registry import Tool

    def run_local(command: str) -> dict:
        return LocalBackend().run(command).to_dict()

    registry.add(Tool(
        "run_local", "Chạy lệnh shell ở máy local (backend execution).",
        {"type": "object", "properties": {"command": {"type": "string"}},
         "required": ["command"]}, run_local, dangerous=True))
