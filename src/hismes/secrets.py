"""Secret sources — phân giải bí mật từ env hoặc file JSON (giống secret_sources).

Thứ tự ưu tiên: biến môi trường → file <data_dir>/secrets.json. Không ghi bí mật
ra log. Mở rộng được cho Bitwarden/Vault qua subclass.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


class SecretResolver:
    def __init__(self, data_dir: str | None = None):
        self._file_cache: dict | None = None
        self._path = Path(data_dir) / "secrets.json" if data_dir else None

    def _file_secrets(self) -> dict:
        if self._file_cache is None:
            self._file_cache = {}
            if self._path and self._path.exists():
                try:
                    self._file_cache = json.loads(self._path.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    self._file_cache = {}
        return self._file_cache

    def get(self, key: str, default: str | None = None) -> str | None:
        if key in os.environ:
            return os.environ[key]
        return self._file_secrets().get(key, default)

    def has(self, key: str) -> bool:
        return self.get(key) is not None

    def keys(self) -> list[str]:
        """Danh sách tên key có sẵn (KHÔNG trả giá trị)."""
        return sorted(set(self._file_secrets().keys()))
