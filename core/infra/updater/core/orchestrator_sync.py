"""把编排源码拷到运行时目录（userspace/system/updater）。

源码在 ``core/infra/updater/core/orchestrator/``；升级过程中必须跑拷贝，
不能 import 本包内的 pipeline（core 正在被镜像覆盖）。
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import List, Sequence

ORCHESTRATOR_SRC = Path(__file__).resolve().parent / "orchestrator"


def _runtime_files() -> Sequence[str]:
    # 与 orchestrator/runtime_manifest.py 共用，避免 handoff / sync 清单漂移
    from core.infra.updater.core.orchestrator.runtime_manifest import (
        ORCHESTRATOR_RUNTIME_FILES,
    )

    return ORCHESTRATOR_RUNTIME_FILES


RUNTIME_FILES: Sequence[str] = _runtime_files()


def sync_orchestrator(dest: Path) -> List[str]:
    """用编排源码覆盖 ``dest``（通常为 ``userspace/system/updater``）。不含 ``__test__``。"""
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    notes: List[str] = []
    for name in RUNTIME_FILES:
        src = ORCHESTRATOR_SRC / name
        if not src.is_file():
            continue
        out = dest / name
        shutil.copy2(src, out)
        notes.append(str(out))
    return notes
