"""隔离沙盒：假版本包 0.6.1+，单级 / 跳级 / 低于地板拒绝。

不碰真实工作树的 core/；依赖环境变量 SKIP_* 跳过 DB/依赖/re-exec。
比手工临时目录更稳：可重复、可进 CI。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

_ORCH = Path(__file__).resolve().parent.parent
_REPO = _ORCH.parents[4]

pytestmark = pytest.mark.force_run


def _system_json(version: str) -> dict:
    return {
        "version": version,
        "min_upgrade_from": "0.6.1",
        "update_plan": {
            "managed_scope": ["core"],
            "update_ignored_paths": ["userspace"],
        },
        "new_features": [f"sandbox {version}"],
    }


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _copy_orchestrator(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for name in (
        "pipeline.py",
        "helper.py",
        "run_apply.py",
        "upgrade_entry.py",
        "site_release.py",
        "handoff.py",
        "upgrade_plan.py",
        "runtime_manifest.py",
        "README.md",
    ):
        src = _ORCH / name
        if src.is_file():
            shutil.copy2(src, dest / name)


def _build_package(pkg_root: Path, *, version: str, plans: dict[str, str] | None = None) -> None:
    """仓库根形态：``pkg_root/ntq-<ver>/core/...``（勿让 zip 顶层只剩 core/）。"""
    name = f"ntq-{version}"
    root = pkg_root / name
    if root.exists():
        shutil.rmtree(root)
    core = root / "core"
    orch = core / "infra" / "updater" / "core" / "orchestrator"
    plans_dir = core / "infra" / "updater" / "upgrade_plans"
    _write_json(core / "system.json", _system_json(version))
    (core / "SANDBOX_MARKER.txt").write_text(f"package-{version}\n", encoding="utf-8")
    _copy_orchestrator(orch)
    plans_dir.mkdir(parents=True, exist_ok=True)
    (plans_dir / "README.md").write_text("# sandbox plans\n", encoding="utf-8")
    for fname, body in (plans or {}).items():
        (plans_dir / fname).write_text(body, encoding="utf-8")


def _zip_package(pkg_root: Path, version: str, zip_path: Path) -> Path:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in (pkg_root / f"ntq-{version}").rglob("*"):
            if p.is_file():
                zf.write(p, p.relative_to(pkg_root).as_posix())
    return zip_path


def _seed_install(install: Path, *, version: str, settings_body: str) -> None:
    if install.exists():
        shutil.rmtree(install)
    _write_json(install / "core" / "system.json", _system_json(version))
    (install / "core" / "SANDBOX_MARKER.txt").write_text(
        f"install-{version}\n", encoding="utf-8"
    )
    _copy_orchestrator(install / "userspace" / "system" / "updater")
    settings = install / "userspace" / "strategies" / "sandbox_demo" / "settings.py"
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(settings_body, encoding="utf-8")


def _run_upgrade(install: Path, *, probe: Path, zip_path: Path) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(_REPO)
    env["NTQ_UPDATE_FORCE_PROBE_JSON"] = str(probe)
    env["NTQ_UPDATE_LOCAL_ZIP"] = str(zip_path)
    for key in (
        "NTQ_UPDATE_SKIP_REEXEC",
        "NTQ_UPDATE_SKIP_RUNTIME_REINSTALL",
        "NTQ_UPDATE_SKIP_DB_MIGRATION",
        "NTQ_UPDATE_SKIP_POST_UPGRADE",
        "NTQ_UPDATE_SKIP_SCHEMA_SNAPSHOT",
        "NTQ_UPDATE_SKIP_INSTALL_STATE",
        "NTQ_UPDATE_SKIP_SLOW_RENEW",
    ):
        env[key] = "1"
    env.pop("NTQ_UPDATE_SKIP_SEMANTIC_PLANS", None)
    env.pop("NTQ_UPDATE_START_PROGRESS_UI_CMD", None)
    env.pop("NTQ_UPDATE_KILL_CMD", None)
    env.pop("NTQ_UPDATE_CONTINUE", None)

    updater_dir = install / "userspace" / "system" / "updater"
    return subprocess.run(
        [
            sys.executable,
            "-u",
            str(updater_dir / "upgrade_entry.py"),
            "-y",
            "--repo-root",
            str(install.resolve()),
        ],
        cwd=str(updater_dir),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


PLAN_061 = """\
id: "0.6.1__sandbox_rename"
to_version: "0.6.1"
fast:
  - op: settings_key_rename
    from: "sandbox_old"
    to: "sandbox_mid"
slow: []
"""

PLAN_062 = """\
id: "0.6.2__sandbox_rename"
to_version: "0.6.2"
fast:
  - op: settings_key_rename
    from: "sandbox_mid"
    to: "sandbox_new"
slow: []
"""


def test_single_step_0_6_1_to_0_6_2(tmp_path: Path):
    """假安装 0.6.1 → 探测 0.6.2 → 记号 package-0.6.2 + Fast 键改写。"""
    root = tmp_path / "sandbox"
    pkgs = root / "pkgs"
    _build_package(pkgs, version="0.6.1")
    _build_package(
        pkgs,
        version="0.6.2",
        plans={"0.6.2__sandbox_rename.yaml": PLAN_062},
    )
    zip_062 = _zip_package(pkgs, "0.6.2", root / "cache" / "ntq-0.6.2.zip")
    probe = root / "cache" / "probe.json"
    _write_json(
        probe,
        {
            "version": "0.6.2",
            "min_upgrade_from": "0.6.1",
            "zip_url": f"file://{zip_062.resolve()}",
        },
    )

    install = root / "install_061"
    _seed_install(
        install,
        version="0.6.1",
        settings_body='settings = {"sandbox_mid": 1}\n',
    )

    proc = _run_upgrade(install, probe=probe, zip_path=zip_062)
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr

    ver = json.loads((install / "core" / "system.json").read_text(encoding="utf-8"))
    assert ver["version"] == "0.6.2"
    assert (install / "core" / "SANDBOX_MARKER.txt").read_text(encoding="utf-8").strip() == (
        "package-0.6.2"
    )
    settings = (install / "userspace" / "strategies" / "sandbox_demo" / "settings.py").read_text(
        encoding="utf-8"
    )
    assert "sandbox_new" in settings
    assert "sandbox_mid" not in settings


PLAN_063 = """\
id: "0.6.3__sandbox_rename"
to_version: "0.6.3"
fast:
  - op: settings_key_rename
    from: "sandbox_mid"
    to: "sandbox_new"
slow: []
"""


def test_reject_below_min_upgrade_from(tmp_path: Path):
    """低于地板 0.6.1 的安装不可自动升。"""
    root = tmp_path / "sandbox"
    pkgs = root / "pkgs"
    _build_package(pkgs, version="0.6.2")
    zip_062 = _zip_package(pkgs, "0.6.2", root / "cache" / "ntq-0.6.2.zip")
    probe = root / "cache" / "probe.json"
    _write_json(
        probe,
        {
            "version": "0.6.2",
            "min_upgrade_from": "0.6.1",
            "zip_url": f"file://{zip_062.resolve()}",
        },
    )
    install = root / "install_060"
    _seed_install(
        install,
        version="0.6.0",
        settings_body='settings = {"sandbox_old": 1}\n',
    )
    proc = _run_upgrade(install, probe=probe, zip_path=zip_062)
    assert proc.returncode != 0
    assert json.loads((install / "core" / "system.json").read_text(encoding="utf-8"))[
        "version"
    ] == "0.6.0"


def test_skip_level_0_6_1_to_0_6_3(tmp_path: Path):
    """跳级 0.6.1 → 0.6.3：0.6.2+0.6.3 Fast 都跑，终态 sandbox_new。"""
    root = tmp_path / "sandbox"
    pkgs = root / "pkgs"
    _build_package(
        pkgs,
        version="0.6.3",
        plans={
            "0.6.2__sandbox_rename.yaml": PLAN_062.replace(
                'from: "sandbox_mid"', 'from: "sandbox_old"'
            ).replace('to: "sandbox_new"', 'to: "sandbox_mid"'),
            "0.6.3__sandbox_rename.yaml": PLAN_063,
        },
    )
    zip_063 = _zip_package(pkgs, "0.6.3", root / "cache" / "ntq-0.6.3.zip")
    probe = root / "cache" / "probe.json"
    _write_json(
        probe,
        {
            "version": "0.6.3",
            "min_upgrade_from": "0.6.1",
            "zip_url": f"file://{zip_063.resolve()}",
        },
    )

    install = root / "install_061"
    _seed_install(
        install,
        version="0.6.1",
        settings_body='settings = {"sandbox_old": 1}\n',
    )

    proc = _run_upgrade(install, probe=probe, zip_path=zip_063)
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr

    ver = json.loads((install / "core" / "system.json").read_text(encoding="utf-8"))
    assert ver["version"] == "0.6.3"
    assert (install / "core" / "SANDBOX_MARKER.txt").read_text(encoding="utf-8").strip() == (
        "package-0.6.3"
    )
    settings = (install / "userspace" / "strategies" / "sandbox_demo" / "settings.py").read_text(
        encoding="utf-8"
    )
    assert "sandbox_new" in settings
    assert "sandbox_old" not in settings
    assert "sandbox_mid" not in settings
