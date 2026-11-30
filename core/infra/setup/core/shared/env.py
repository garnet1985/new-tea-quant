"""
安装流程共用工具（供根目录 install.py 与各 setup/*/install.py 使用）。

职责：仓库路径、sys.path、虚拟环境、打印、环境变量读取、单步子进程调用。
不包含：安装步骤顺序与编排（由根目录 install.py 负责）。

各子目录 install.py 负责该步的具体逻辑。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import ClassVar, Sequence

from core.infra.cmd_layout import CmdLayout


def discover_repo_root(start: Path | None = None) -> Path:
    """向上找到同时含 ``install.py`` 与 ``core/system.json`` 的仓库根。"""
    here = (start or Path(__file__)).resolve()
    if here.is_file():
        here = here.parent
    for p in [here, *here.parents]:
        if (p / "core" / "system.json").is_file() and (p / "install.py").is_file():
            return p
    raise RuntimeError(f"cannot locate repo root from {here}")


class NewTeaQuantSetup:
    """安装共用：路径、venv、打印、环境约定；不定义「要跑哪些步骤」。"""

    repo_root: ClassVar[Path] = discover_repo_root()
    venv_dir: ClassVar[Path] = repo_root / "venv"
    # userspace 安装模板（zip / meta）在步骤 assets 内
    init_userspace_dir: ClassVar[Path] = (
        Path(__file__).resolve().parent.parent
        / "steps"
        / "init_userspace"
        / "assets"
    )

    @classmethod
    def ensure_sys_path(cls) -> None:
        """将仓库根加入 sys.path，便于导入 core（幂等）。"""
        r = str(cls.repo_root)
        if r not in sys.path:
            sys.path.insert(0, r)

    @classmethod
    def interpreter_version(cls, python: Path) -> tuple[int, int]:
        """读取解释器的主次版本，不启动项目代码。"""
        proc = subprocess.run(
            [
                str(python),
                "-c",
                "import sys; print(sys.version_info[0], sys.version_info[1])",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        parts = proc.stdout.split()
        if proc.returncode != 0 or len(parts) != 2:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise SystemExit(f"无法读取 Python 版本: {python}\n{detail}")
        return int(parts[0]), int(parts[1])

    @classmethod
    def require_supported_venv(cls, python: Path) -> None:
        """已有 venv 低于 core.system 最低版本时停止，避免继续沿用旧解释器。"""
        from core.system import python_minimum

        got = cls.interpreter_version(python)
        need = python_minimum()
        if got >= need:
            return
        raise SystemExit(
            f"虚拟环境 {python} 是 Python {got[0]}.{got[1]}，"
            f"项目最低要求 {need[0]}.{need[1]}。"
            f"请删除 venv/ 后用 Python {need[0]}.{need[1]} 及以上重新创建。"
        )

    @classmethod
    def venv_python(cls) -> Path:
        if os.name == "nt":
            return cls.venv_dir / "Scripts" / "python.exe"
        return cls.venv_dir / "bin" / "python"

    @staticmethod
    def in_virtualenv() -> bool:
        """标准库 venv：prefix 与 base_prefix 不同即视为在虚拟环境中。"""
        return sys.prefix != sys.base_prefix

    @classmethod
    def _resolve_entry_script(cls, entry_script: str | Path | None) -> Path:
        """解析入口脚本路径（``launcher.py`` / ``install.py`` 等，而非固定 install.py）。"""
        if entry_script is not None:
            return Path(entry_script).resolve()
        raw = Path(sys.argv[0])
        if raw.is_absolute():
            return raw.resolve()
        return (cls.repo_root / raw).resolve()

    @classmethod
    def ensure_venv(cls, entry_script: str | Path | None = None) -> None:
        """
        未在 venv 中时创建 venv/ 并用其解释器替换当前进程。

        重启时保留**当前入口脚本**（``sys.argv[0]``），避免 ``launcher.py`` 被误换成 ``install.py``。
        """
        if cls.in_virtualenv():
            cls.require_supported_venv(Path(sys.executable))
            print(f"使用虚拟环境解释器: {sys.executable}", flush=True)
            return
        raw = os.environ.get("NTQ_SKIP_AUTO_VENV", "").strip().lower()
        if raw in ("1", "true", "yes"):
            cls.require_supported_venv(Path(sys.executable))
            print(f"已跳过自动 venv，当前解释器: {sys.executable}", flush=True)
            return

        vpy = cls.venv_python()
        if not vpy.is_file():
            print("正在创建虚拟环境 venv/ …", flush=True)
            subprocess.run(
                [sys.executable, "-m", "venv", str(cls.venv_dir)],
                cwd=str(cls.repo_root),
                check=True,
            )
        else:
            print(f"检测到已有虚拟环境: {vpy}", flush=True)
        cls.require_supported_venv(vpy)
        entry = cls._resolve_entry_script(entry_script)
        print(f"切换到虚拟环境解释器: {vpy}", flush=True)
        argv = [str(vpy), str(entry)] + sys.argv[1:]
        os.execv(str(vpy), argv)

    @classmethod
    def ensure_venv_for_setup_step(cls, script_path: str | Path) -> None:
        """
        setup/*/install.py 直接执行时，也默认切到项目 venv 解释器。

        - 与 ensure_venv() 相同：均重启当前入口脚本；本方法用于 setup 子步骤路径解析。
        - 目的：避免用户只跑某一步时把依赖装到系统 Python，或运行时缺少依赖（如 pandas）。
        - 可用 NTQ_SKIP_AUTO_VENV=1 关闭该行为。
        """
        if cls.in_virtualenv():
            cls.require_supported_venv(Path(sys.executable))
            return
        raw = os.environ.get("NTQ_SKIP_AUTO_VENV", "").strip().lower()
        if raw in ("1", "true", "yes"):
            cls.require_supported_venv(Path(sys.executable))
            return

        vpy = cls.venv_python()
        if not vpy.is_file():
            # 尽量自给自足：没有 venv 时先创建，再重启到 venv
            print("正在创建虚拟环境 venv/ …", flush=True)
            subprocess.run(
                [sys.executable, "-m", "venv", str(cls.venv_dir)],
                cwd=str(cls.repo_root),
                check=True,
            )
        cls.require_supported_venv(vpy)
        sp = Path(script_path).resolve()
        argv = [str(vpy), str(sp)] + sys.argv[1:]
        os.execv(str(vpy), argv)

    @classmethod
    def to_root_dir(cls) -> None:
        os.chdir(cls.repo_root)

    @classmethod
    def print_info(cls, title: str, msg: str, icon: str | None = None) -> None:
        icon_map = {
            "success": CmdLayout.icon.get("success"),
            "green_dot": CmdLayout.icon.get("green_dot"),
            "failed": CmdLayout.icon.get("error"),
            "ongoing": CmdLayout.icon.get("ongoing"),
        }
        icon_text = icon_map.get(icon, "")
        if icon:
            print(f"\n{icon_text} {title}: {msg}")
        else:
            print(f"\n{title}: {msg}")

    @classmethod
    def print_heading(cls, title: str, *, done: bool = False) -> None:
        line = "=" * 60
        prefix = "\n" if done else ""
        print(f"{prefix}{line}")
        print(f"  {title}")
        print(f"{line}\n")

    @staticmethod
    def print_check_item(status: str, msg: str) -> None:
        marks = {
            "running": CmdLayout.icon.get("ongoing"),
            "done": CmdLayout.icon.get("success"),
            "warn": CmdLayout.icon.get("warning"),
            "skip": "[SKIP]",
            "fail": CmdLayout.icon.get("error"),
        }
        mark = marks.get(status, CmdLayout.icon.get("info"))
        print(f"{mark} {msg}", flush=True)

    @staticmethod
    def print_check_ok(msg: str) -> None:
        print(f"{CmdLayout.icon.get('success')} {msg}", flush=True)

    @staticmethod
    def print_check_fail(msg: str) -> None:
        print(f"{CmdLayout.icon.get('error')} {msg}", flush=True)

    @staticmethod
    def print_check_info(msg: str) -> None:
        print(f"[info] -> {msg}", flush=True)

    @classmethod
    def check_file_exists(cls, path: Path, ok_msg: str, fail_msg: str) -> bool:
        if path.is_file():
            cls.print_check_ok(ok_msg)
            return True
        cls.print_check_fail(f"{fail_msg}: {path}")
        return False

    @classmethod
    def install_script_path(cls, step_name: str) -> Path:
        return (
            Path(__file__).resolve().parent.parent
            / "steps"
            / step_name
            / "install.py"
        )

    @classmethod
    def run_install_script(
        cls,
        step_name: str,
        script_args: Sequence[str] = (),
        extra_env: dict | None = None,
    ) -> int:
        script = cls.install_script_path(step_name)
        if not script.is_file():
            cls.print_check_item("fail", f"未找到步骤脚本: {script}")
            return 1
        env = os.environ.copy()
        if extra_env:
            env.update({str(key): str(value) for key, value in extra_env.items()})
        cmd = [sys.executable, str(script), *script_args]
        r = subprocess.run(cmd, cwd=str(cls.repo_root), env=env)
        return int(r.returncode)
