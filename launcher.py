#!/usr/bin/env python3
"""
UI 启动入口。

  python3 launcher.py        生产：入口 :8888（BFF 托管 fed/build）
  python3 launcher.py -d     开发：浏览器 :8000（CRA），BFF API 共用 :8888
"""
from __future__ import annotations

from core.infra.cmd_layout import i

import argparse
import os
import sys

# Windows GBK 编码兼容：强制 UTF-8 输出，保留 emoji 符号
if sys.platform == "win32" and sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from core.infra.project_context import ProjectContext
from core.infra.setup import Setup


def _env_truthy(name: str) -> bool:
    return str(os.environ.get(name) or "").strip().lower() in ("1", "true", "yes", "on")


def _ensure_bootstrap_yaml() -> None:
    """空 venv 下 UI 前置检查会导入 module_manager，需要 PyYAML。"""
    try:
        import yaml  # noqa: F401
        return
    except ModuleNotFoundError:
        pass
    from core.infra.utils import Utils

    print("引导安装 PyYAML…", flush=True)
    Utils.pkg.announce()
    if Utils.pkg.run_pip(["install", "pyyaml==6.0.3"]) != 0:
        raise RuntimeError("引导安装 PyYAML 失败\n" + Utils.pkg.pip_hint())


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    dev_port = ProjectContext.config.get_ui_dev_port()
    bff_port = ProjectContext.config.get_ui_bff_port()
    parser = argparse.ArgumentParser(description="New Tea Quant UI Launcher")
    parser.add_argument(
        "-d",
        "-dev",
        "--dev",
        action="store_true",
        dest="dev",
        help=f"开发模式（浏览器 :{dev_port}，共享 BFF :{bff_port}）",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    Setup.runtime.set_ui_dev_mode(args.dev)

    Setup.env.to_root_dir()
    Setup.env.ensure_venv(entry_script=Setup.env.repo_root() / "launcher.py")

    try:
        _ensure_bootstrap_yaml()
    except Exception as e:
        print(f"{i('error')} 启动失败: {e}", flush=True)
        return 1

    mode = "开发" if args.dev else "生产"
    print(f"UI {mode}模式", flush=True)

    ok, msg = Setup.runtime.check_ui_prerequisites()
    if not ok:
        print(f"{i('error')} {msg}", flush=True)
        return 1

    # 升级进度 UI：流水线会自行装依赖；跳过以免与 upgrade pipeline 抢装
    if _env_truthy("NTQ_LAUNCHER_SKIP_INSTALL"):
        print("跳过依赖安装（NTQ_LAUNCHER_SKIP_INSTALL）", flush=True)
    elif Setup.runtime.needs_install("ui"):
        print("正在安装 UI 依赖…", flush=True)
        try:
            Setup.runtime.install_ui(force=True)
        except Exception as e:
            print(f"{i('error')} 安装失败: {e}", flush=True)
            return 1
    else:
        print("依赖已就绪", flush=True)

    if Setup.license.is_accepted():
        try:
            Setup.license.apply_trace_consent()
            Setup.trace.app_start(entry="ui")
        except Exception:
            pass

    try:
        Setup.runtime.launch_ui()
    except Exception as e:
        print(f"{i('error')} 启动失败: {e}", flush=True)
        print("若页面仍能打开但 /api 报错，请执行: python devcli.py uk", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
