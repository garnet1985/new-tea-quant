"""在策略 ``settings.py`` 中改写顶层 ``is_enabled``（True/False 字面量）。"""

from __future__ import annotations

import re
from pathlib import Path


def set_is_enabled_in_settings_py(settings_file: Path, enabled: bool) -> None:
    path = Path(settings_file)
    if not path.is_file():
        raise ValueError(f"缺少 settings.py: {path}")
    text = path.read_text(encoding="utf-8")
    target = "True" if enabled else "False"
    new_text, count = re.subn(
        r'("is_enabled"\s*:\s*)(True|False)',
        rf"\1{target}",
        text,
        count=1,
    )
    if count != 1:
        raise ValueError(f"无法在 {path} 中将 is_enabled 设为 {target}")
    path.write_text(new_text, encoding="utf-8")


__all__ = ["set_is_enabled_in_settings_py"]
