"""Cấu hình runtime cho Hismes Agent.

Đọc từ biến môi trường + file config.json (tùy chọn). API key chỉ giữ trong
RAM, không ghi đĩa cùng config.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path

DEFAULT_DATA_DIR = os.getenv("HISMES_DATA_DIR", str(Path.home() / ".hismes"))

_dotenv_loaded = False


def _load_dotenv(path: str = ".env") -> None:
    """Nạp file .env (cwd) vào os.environ; KHÔNG ghi đè biến đã có. Chạy một lần."""
    global _dotenv_loaded
    if _dotenv_loaded:
        return
    _dotenv_loaded = True
    p = Path(path)
    if not p.exists():
        return
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            k, v = k.strip(), v.strip().strip('"\'')
            os.environ.setdefault(k, v)
    except OSError:
        pass


@dataclass
class Config:
    # Provider LLM (OpenAI-compatible: OpenAI / OpenRouter / endpoint local)
    provider: str = "openai-compatible"
    base_url: str = os.getenv("HISMES_BASE_URL", "https://openrouter.ai/api/v1")
    model: str = os.getenv("HISMES_MODEL", "anthropic/claude-3.5-sonnet")
    # api_key KHÔNG lưu ra config.json — chỉ đọc từ env/runtime
    api_key: str | None = field(default=None, repr=False)

    data_dir: str = DEFAULT_DATA_DIR
    system_prompt: str = (
        "You are Hismes, a helpful, self-improving AI agent. You have persistent "
        "memory, can use tools, and learn skills from experience. Be concise and "
        "act decisively. Use tools when they help; explain what you do."
    )
    max_tool_iterations: int = 8
    temperature: float = 0.7
    max_retries: int = 3            # retry khi provider lỗi tạm thời (429/5xx)
    min_interval: float = 0.0       # giây tối thiểu giữa các lần gọi LLM (rate limit)
    compress_threshold: int = 40    # nén hội thoại khi lịch sử vượt ngưỡng này
    max_tools_per_call: int = 24    # số tool gửi cho LLM mỗi lượt (0 = tất cả)
    max_skills_in_prompt: int = 15  # số skill liên quan chèn vào system prompt

    def __post_init__(self) -> None:
        _load_dotenv()   # nạp .env (cwd) vào env nếu có, không ghi đè biến sẵn có
        if self.api_key is None:
            self.api_key = (
                os.getenv("HISMES_API_KEY")
                or os.getenv("OPENROUTER_API_KEY")
                or os.getenv("OPENAI_API_KEY")
            )
        Path(self.data_dir).mkdir(parents=True, exist_ok=True)

    # ── Persistence (không bao giờ ghi api_key) ──
    @property
    def _config_file(self) -> Path:
        return Path(self.data_dir) / "config.json"

    def save(self) -> None:
        data = asdict(self)
        data.pop("api_key", None)  # bảo mật: không ghi key ra đĩa
        self._config_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, data_dir: str | None = None) -> "Config":
        data_dir = data_dir or DEFAULT_DATA_DIR
        f = Path(data_dir) / "config.json"
        if f.exists():
            try:
                raw = json.loads(f.read_text(encoding="utf-8"))
                raw.pop("api_key", None)
                return cls(**{**raw, "data_dir": data_dir})
            except (json.JSONDecodeError, TypeError):
                pass
        return cls(data_dir=data_dir)
