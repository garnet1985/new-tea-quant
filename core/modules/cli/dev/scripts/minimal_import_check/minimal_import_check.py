#!/usr/bin/env python3
"""
UI 最小依赖 import 冒烟：仅在 ``core/bff/requirements.txt`` 已安装的环境下，
验证 launcher / BFF 冷启动链不会因顶层 import 拉起未声明的三方包。

用法::

    python -m core.modules.cli.dev.scripts.minimal_import_check
    python devcli.py ic

CI 见 ``.github/workflows/ci.yml`` 任务 ``minimal-ui-imports``。

驱动脚本刻意不依赖 PyYAML / CmdLayout 全量门面：CI host 是裸 Python 3.11，
仅创建隔离 venv 并安装 BFF requirements 后跑探针。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import textwrap
import venv
from dataclasses import dataclass
from pathlib import Path

# core/modules/cli/dev/scripts/minimal_import_check/minimal_import_check.py → repo root
REPO_ROOT = Path(__file__).resolve().parents[6]
BFF_REQUIREMENTS = REPO_ROOT / "core" / "bff" / "requirements.txt"
DEFAULT_VENV_DIR = REPO_ROOT / ".ntq" / "ci-minimal-venv"


@dataclass(frozen=True)
class ImportCheck:
    """单条 import 探针。"""

    check_id: str
    code: str
    description: str = ""


# 与 launcher.py / install_ui_runtime / BFF 注册蓝图对齐；勿在此调用 launch_ui_stack 或 ensure_venv。
UI_BOOTSTRAP_CHECKS: tuple[ImportCheck, ...] = (
    ImportCheck(
        "project_context.ui_ports",
        "from core.infra.project_context import ProjectContext; ProjectContext.config.get_ui_listen_ports()",
        "UI 端口（default_config/ui.json）",
    ),
    ImportCheck(
        "core.system",
        "from core.system import python_minimum, system_meta",
        "launcher / install_runtime 版本元信息",
    ),
    ImportCheck(
        "setup.facade",
        "from core.infra.setup import Setup",
        "安装域门面",
    ),
    ImportCheck(
        "core.bff.app",
        textwrap.dedent(
            """
            from core.bff.app import create_app
            create_app()
            """
        ).strip(),
        "BFF 注册全部蓝图（含 setup / workbench 路由模块）",
    ),
    ImportCheck(
        "setup.steps.sys_req_check",
        textwrap.dedent(
            """
            import os
            os.environ["NTQ_SKIP_AUTO_VENV"] = "1"
            import importlib.util
            path = os.path.join(
                "core", "infra", "setup", "core", "steps", "sys_req_check", "install.py"
            )
            spec = importlib.util.spec_from_file_location("ntq_sys_req_check", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            """
        ).strip(),
        "UI Setup 首步 install 脚本（sys_req_check）",
    ),
)


def _mark(ok: bool) -> str:
    return "[OK]" if ok else "[FAIL]"


def _pip_hint() -> str:
    return (
        "无法连接依赖源（或超时）。可强制镜像或官方源：\n"
        "  USE_CHINA_MIRROR=1 python install.py\n"
        "  USE_CHINA_MIRROR=0 python install.py"
    )


def _parse_pkg_version(raw: str) -> tuple:
    parts: list[int] = []
    for chunk in str(raw or "").strip().split("."):
        digits = ""
        for ch in chunk:
            if ch.isdigit():
                digits += ch
            else:
                break
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts)


def _version_meets(installed: str, minimum: tuple) -> bool:
    if not installed:
        return False
    got = _parse_pkg_version(installed)
    n = max(len(got), len(minimum))
    got = got + (0,) * (n - len(got))
    need = minimum + (0,) * (n - len(minimum))
    return got >= need


def _run_pip(pip_argv: list[str], *, python: str) -> int:
    """Host 可能无 Utils/PyYAML；用官方源直装（CI）。有 Utils 时走镜像重试。"""
    try:
        from core.infra.utils import Utils

        return int(Utils.pkg.run_pip(pip_argv, python=python) or 0)
    except ModuleNotFoundError:
        cmd = [python, "-m", "pip", "--disable-pip-version-check", *pip_argv]
        return int(subprocess.run(cmd).returncode or 0)


def _announce_pkg() -> None:
    try:
        from core.infra.utils import Utils

        Utils.pkg.announce()
    except ModuleNotFoundError:
        return


def _probe_import(python: Path, repo_root: Path, check: ImportCheck) -> tuple[bool, str]:
    lines = [
        "import os",
        "import sys",
        f"repo = {str(repo_root)!r}",
        "os.chdir(repo)",
        "if repo not in sys.path:",
        "    sys.path.insert(0, repo)",
        'os.environ.setdefault("NTQ_SKIP_AUTO_VENV", "1")',
    ]
    lines.extend(line for line in check.code.strip().splitlines())
    wrapper = "\n".join(lines)
    env = os.environ.copy()
    env["NTQ_SKIP_AUTO_VENV"] = "1"
    env["PYTHONPATH"] = str(repo_root)
    proc = subprocess.run(
        [str(python), "-c", wrapper],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
    )
    if proc.returncode == 0:
        return True, ""
    err = (proc.stderr or proc.stdout or "").strip()
    return False, err or f"exit code {proc.returncode}"


def _venv_python(venv_dir: Path) -> Path:
    return venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _venv_pip_version(python: Path) -> str:
    proc = subprocess.run(
        [str(python), "-c", "from importlib.metadata import version; print(version('pip'))"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return ""
    return (proc.stdout or "").strip()


def _venv_python_version(python: Path) -> tuple[int, int]:
    try:
        proc = subprocess.run(
            [
                str(python),
                "-c",
                "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')",
            ],
            capture_output=True,
            text=True,
        )
    except OSError:
        return (0, 0)
    if proc.returncode != 0:
        return (0, 0)
    raw = (proc.stdout or "").strip()
    try:
        major_s, minor_s = raw.split(".", 1)
        return (int(major_s), int(minor_s))
    except ValueError:
        return (0, 0)


def _ensure_venv(venv_dir: Path) -> Path:
    vpy = _venv_python(venv_dir)
    min_py = (3, 11)
    need_create = not vpy.is_file()
    if not need_create:
        ver = _venv_python_version(vpy)
        if ver < min_py:
            print(
                f"最小环境 Python {ver[0]}.{ver[1]} < {min_py[0]}.{min_py[1]}，重建: {venv_dir}",
                flush=True,
            )
            need_create = True
    if need_create:
        print(f"创建最小环境 venv: {venv_dir}", flush=True)
        builder = venv.EnvBuilder(with_pip=True, clear=True)
        builder.create(venv_dir)
        vpy = _venv_python(venv_dir)
    print(f"安装 BFF 依赖: {BFF_REQUIREMENTS}", flush=True)
    if not BFF_REQUIREMENTS.is_file():
        raise FileNotFoundError(BFF_REQUIREMENTS)
    _announce_pkg()
    pip_ver = _venv_pip_version(vpy)
    if _version_meets(pip_ver, (24, 0)):
        print(f"pip {pip_ver} 已满足，跳过升级。", flush=True)
    else:
        print("正在升级 pip…", flush=True)
        if _run_pip(["install", "--upgrade", "pip"], python=str(vpy)) != 0:
            raise RuntimeError("升级 pip 失败\n" + _pip_hint())
    print("正在安装 BFF 依赖（已装过会很快）…", flush=True)
    if (
        _run_pip(
            [
                "install",
                "--no-compile",
                "--only-binary",
                "numpy,pandas,duckdb,psycopg2-binary,cffi,curl-cffi,lxml,mini-racer,psutil",
                "-r",
                str(BFF_REQUIREMENTS),
            ],
            python=str(vpy),
        )
        != 0
    ):
        raise RuntimeError("安装 BFF 依赖失败\n" + _pip_hint())
    return vpy


def run_ui_bootstrap_checks(*, python: Path, repo_root: Path = REPO_ROOT) -> list[tuple[ImportCheck, str]]:
    failures: list[tuple[ImportCheck, str]] = []
    for check in UI_BOOTSTRAP_CHECKS:
        ok, err = _probe_import(python, repo_root, check)
        print(f"  {_mark(ok)} {check.check_id}", flush=True)
        if not ok:
            failures.append((check, err))
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="UI 最小依赖 import 冒烟检查")
    parser.add_argument(
        "--python",
        default="",
        help="用于探针的解释器；默认在 --venv-dir 或临时 venv 中创建",
    )
    parser.add_argument(
        "--venv-dir",
        default=str(DEFAULT_VENV_DIR),
        help=f"最小 venv 目录（默认 {DEFAULT_VENV_DIR}）",
    )
    parser.add_argument(
        "--no-create-venv",
        action="store_true",
        help="不创建/安装 venv，使用 --python 或当前 sys.executable",
    )
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT),
        help="仓库根目录（默认自动检测）",
    )
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve()

    if args.no_create_venv:
        # 勿 resolve()：macOS venv/bin/python 链到系统框架时，resolve 会丢掉 site-packages。
        python = Path(args.python or sys.executable)
        if not python.is_file():
            print(f"解释器不存在: {python}", file=sys.stderr)
            return 2
    else:
        venv_dir = Path(args.venv_dir).resolve()
        venv_dir.parent.mkdir(parents=True, exist_ok=True)
        python = _ensure_venv(venv_dir)

    print(f"探针解释器: {python}", flush=True)
    print(f"依赖清单: {BFF_REQUIREMENTS}", flush=True)
    print("开始 import 检查:", flush=True)

    failures = run_ui_bootstrap_checks(python=python, repo_root=repo_root)
    if not failures:
        print(f"{_mark(True)} 全部通过。", flush=True)
        return 0

    print(f"\n失败 {len(failures)} 项:", file=sys.stderr, flush=True)
    for check, err in failures:
        print(f"\n--- {check.check_id} ---", file=sys.stderr, flush=True)
        if check.description:
            print(check.description, file=sys.stderr, flush=True)
        print(err, file=sys.stderr, flush=True)
    print(
        "\n提示: 将重依赖移入函数内 import，或把缺失包加入 core/bff/requirements.txt；"
        "工作台首请求栈需全量 requirements.txt，不在本检查范围。",
        file=sys.stderr,
        flush=True,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
