#!/usr/bin/env python3
"""
安装流程步骤：初始化 userspace 目录。

行为：
- 从 core/infra/setup/core/steps/init_userspace/assets 自动读取唯一 zip 包（没有或有多个都报错）
- 解压到目标目录（默认 <repo>/userspace，或沿用已有 .ntq/userspace-path.json）
- 写入 .ntq/userspace-path.json 供 ProjectContext 读取
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

_REPO_ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "install.py").is_file() and (p / "core" / "system.json").is_file()
)
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from core.infra.setup.core.shared.env import NewTeaQuantSetup

NewTeaQuantSetup.ensure_venv_for_setup_step(__file__)

from core.infra.project_context import ProjectContext

INIT_USERSPACE_DIR = NewTeaQuantSetup.init_userspace_dir
STATE_FILE = _REPO_ROOT / ".ntq" / "userspace-path.json"


def _resolve_zip() -> Path:
    zip_files = sorted(INIT_USERSPACE_DIR.glob("*.zip"))
    if not zip_files:
        raise FileNotFoundError(f"未找到 userspace zip，请放置到: {INIT_USERSPACE_DIR}")
    if len(zip_files) > 1:
        names = ", ".join(p.name for p in zip_files)
        raise RuntimeError(f"core/infra/setup/core/steps/init_userspace/assets 下检测到多个 zip，请只保留一个: {names}")
    return zip_files[0]


def _write_userspace_state(userspace_path: Path) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "userspacePath": str(userspace_path.resolve()),
    }
    STATE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    ProjectContext.cache.clear_userspace_cache()


def _is_userspace_structure_ready(target: Path) -> bool:
    # 最小完整性检查：后续 db_connection 必须依赖该文件。
    required = target / "system" / "config" / "database" / "common.json"
    return required.is_file()


def _is_junk_name(name: str) -> bool:
    return name in {".DS_Store"} or name.startswith("._")


def _is_runtime_leftover(relative: Path) -> bool:
    """安装进度 / trace 可能先落下 ``.ntq``（旧根或 ``system/.ntq``）。"""
    return ".ntq" in relative.parts


def _is_hollow_userspace(target: Path) -> bool:
    """
    目录已存在但还不是可用 userspace。

    安装开始时进度和 trace 会先写入 ``userspace/system/.ntq/``，此时目录非空却没有
    ``system/config/database/common.json``；应视为可覆盖的空壳，而不是冲突。
    """
    if not target.is_dir() or _is_userspace_structure_ready(target):
        return False
    for path in target.rglob("*"):
        relative = path.relative_to(target)
        if _is_runtime_leftover(relative) or _is_junk_name(path.name):
            continue
        if path.is_dir():
            continue
        return False
    return True


def _extract_zip(zip_path: Path, target: Path) -> None:
    if target.exists():
        raise RuntimeError(f"目标路径已存在，请先清理后重试: {target}")

    # 先解压到临时目录，便于做结构归一化（拍平 userspace/ 外层目录）并过滤 macOS 垃圾目录。
    with tempfile.TemporaryDirectory(prefix="ntq_userspace_") as td:
        tmp_root = Path(td)
        with zipfile.ZipFile(zip_path, "r") as zf:
            valid_members = []
            for info in zf.infolist():
                name = info.filename
                if not name:
                    continue
                parts = Path(name).parts
                if "__MACOSX" in parts:
                    continue
                if any(part.startswith("._") for part in parts):
                    continue
                valid_members.append(info)
            zf.extractall(tmp_root, members=valid_members)

        # 兼容 userspace.zip 中以 userspace/ 作为外层目录的打包方式，自动拍平。
        inner_root = tmp_root / "userspace"
        source_root = inner_root if inner_root.exists() else tmp_root

        target.mkdir(parents=True, exist_ok=True)
        for child in source_root.iterdir():
            shutil.move(str(child), str(target / child.name))


def _ensure_default_database_config(target: Path) -> None:
    """init zip 不含用户库配置；默认 DuckDB，与安装向导/文档一致。"""
    common_json = target / "system" / "config" / "database" / "common.json"
    if common_json.is_file():
        return
    common_json.parent.mkdir(parents=True, exist_ok=True)
    common_json.write_text(
        json.dumps({"database_type": "duckdb"}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    NewTeaQuantSetup.print_check_info(
        "未找到 database/common.json，已写入默认 DuckDB 配置（可在设置中改为 MySQL/PostgreSQL）"
    )


def main() -> int:
    target_path = os.getenv("NTQ_USERSPACE_TARGET_PATH", "")
    conflict_policy = os.getenv("NTQ_USERSPACE_CONFLICT_POLICY", "skip").strip().lower() or "skip"
    if conflict_policy not in ("skip", "overwrite"):
        conflict_policy = "skip"
    zip_path = _resolve_zip()
    try:
        target = ProjectContext.path.resolve_userspace_target(target_path or None)
    except (ValueError, PermissionError, OSError) as exc:
        raise RuntimeError(f"userspace 路径非法或无权限: {exc}") from exc
    if target.exists():
        if conflict_policy == "skip" and _is_userspace_structure_ready(target):
            NewTeaQuantSetup.print_check_item("warn", f"目标路径已存在，按策略跳过解压: {target}")
            _write_userspace_state(target)
            NewTeaQuantSetup.print_check_ok(f"userspace 初始化完成（跳过覆盖）: {target}")
            NewTeaQuantSetup.print_check_info(f"userspace 路径状态已写入: {STATE_FILE}")
            return 0
        if conflict_policy == "overwrite" or _is_hollow_userspace(target):
            reason = "按策略覆盖" if conflict_policy == "overwrite" else "仅有临时 .ntq，清理后重新初始化"
            NewTeaQuantSetup.print_check_item("warn", f"目标路径已存在，{reason}: {target}")
            shutil.rmtree(target)
        else:
            raise RuntimeError(
                "目标路径已存在，但不是可用的 userspace 结构（缺少 system/config/database/common.json）。"
                f"请改用“覆盖”或清理后重试: {target}"
            )

    _extract_zip(zip_path, target)
    _ensure_default_database_config(target)
    _write_userspace_state(target)
    NewTeaQuantSetup.print_check_ok(f"userspace 初始化完成: {target}")
    NewTeaQuantSetup.print_check_info(f"userspace 路径状态已写入: {STATE_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
