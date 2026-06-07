"""Plugin system — nạp tool từ file Python ngoài.

Quét các thư mục plugin (./plugins và <data_dir>/plugins). Mỗi file .py có thể:
  - định nghĩa hàm `register(registry, agent)` → tự đăng ký tool tùy ý, hoặc
  - chứa các hàm gắn @tool (decorator trong hismes.tools.registry).

Trả về danh sách tên plugin đã nạp.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path


def _plugin_dirs(agent) -> list[Path]:
    dirs = [Path("plugins"), Path(agent.config.data_dir) / "plugins"]
    out = []
    for d in dirs:
        if d.is_dir() and d not in out:
            out.append(d)
    return out


def load_plugins(agent) -> list[str]:
    loaded: list[str] = []
    for d in _plugin_dirs(agent):
        for f in sorted(d.glob("*.py")):
            if f.name.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location(f"hismes_plugin_{f.stem}", f)
                if not spec or not spec.loader:
                    continue
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
            except Exception:
                continue   # plugin lỗi không làm sập agent

            registered = False
            # 1) hàm register(registry, agent)
            if hasattr(mod, "register") and callable(mod.register):
                try:
                    mod.register(agent.tools, agent)
                    registered = True
                except Exception:
                    pass
            # 2) các hàm gắn @tool
            for attr in vars(mod).values():
                meta = getattr(attr, "_tool", None)
                if meta is not None:
                    agent.tools.add(meta)
                    registered = True
            if registered:
                loaded.append(f.stem)
    return loaded
