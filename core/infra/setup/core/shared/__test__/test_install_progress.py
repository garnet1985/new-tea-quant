"""安装按步骤记进度，导入按表记进度。完成数不含失败的表。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from core.infra.progress import Progress

pytestmark = pytest.mark.force_run


@pytest.fixture
def progress_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("NTQ_PROGRESS_DIR", str(tmp_path))
    monkeypatch.setenv("NTQ_PROGRESS_FLUSH_DELAY", "0")

    Progress.reset_for_tests()
    yield tmp_path
    Progress.reset_for_tests()


def test_import_progress_counts_finished_tables_only(progress_dir):
    from core.infra.setup.core.shared.install_progress import (
        begin_import_table,
        close_import,
        fail_import_table,
        finish_import_table,
        open_import,
        read_import_progress,
    )

    open_import(["cpi", "stock_list"], done_names=["cpi"])
    begin_import_table("stock_list")
    running = read_import_progress()
    assert running["running"] is True
    assert running["phase"] == "importing"
    assert running["completedCount"] == 1
    assert running["totalTables"] == 2
    assert running["currentTable"] == "stock_list"
    assert running["ratio"] == 0.5

    fail_import_table("stock_list", "超时")
    begin_import_table("stock_list")
    retrying = read_import_progress()
    assert retrying["completedCount"] == 1
    assert retrying["currentTable"] == "stock_list"

    finish_import_table("stock_list")
    close_import()
    done = read_import_progress()
    assert done["running"] is False
    assert done["phase"] == ""
    assert done["completedCount"] == 2
    assert done["currentTable"] == ""
    assert (progress_dir / "import.json").is_file()


def test_import_download_phase_text(progress_dir):
    from core.infra.setup.core.shared.install_progress import (
        begin_import_download,
        clear_import_progress,
        close_import,
        finish_import_download,
        open_import,
        read_import_progress,
        tick_import_download,
    )

    begin_import_download()
    downloading = read_import_progress()
    assert downloading["running"] is True
    assert downloading["phase"] == "downloading"
    from core.infra.locale import Locale

    assert Locale.t("infra.setup.progress.download") in downloading["statusText"]
    assert downloading["totalTables"] == 0
    assert downloading["downloadedBytes"] == 0

    tick_import_download(5 * 1024 * 1024, 20 * 1024 * 1024)
    mid = read_import_progress()
    assert mid["phase"] == "downloading"
    assert mid["downloadedBytes"] == 5 * 1024 * 1024
    assert mid["totalBytes"] == 20 * 1024 * 1024
    assert mid["ratio"] == 0.25
    assert "5.0/20.0 MB" in mid["statusText"]
    assert "25%" in mid["statusText"]

    tick_import_download(
        8 * 1024 * 1024,
        20 * 1024 * 1024,
        parts_done=2,
        parts_total=5,
    )
    parted = read_import_progress()
    assert parted["phase"] == "downloading"
    assert "2/5" in parted["statusText"]
    assert "8.0/20.0 MB" in parted["statusText"]

    finish_import_download()
    # 下载刚结束、尚未 open_import 时，不能被读成导表 1/1。
    after_download = read_import_progress()
    assert after_download["phase"] == "preparing"
    assert after_download["totalTables"] == 0

    open_import(["cpi"])
    importing = read_import_progress()
    assert importing["phase"] == "importing"
    assert importing["totalTables"] == 1
    assert importing["statusText"] == ""

    close_import()
    assert read_import_progress()["running"] is False
    clear_import_progress()
    cleared = read_import_progress()
    assert cleared["running"] is False
    assert cleared["totalTables"] == 0
    assert cleared["phase"] == ""


def test_bind_install_progress_dir_uses_target_userspace(tmp_path, monkeypatch):
    from core.infra.setup.core.shared.install_progress import bind_install_progress_dir

    monkeypatch.delenv("NTQ_PROGRESS_DIR", raising=False)
    target = tmp_path / "ext-us"
    progress = bind_install_progress_dir(target)
    assert progress == (target / "system" / ".ntq" / "tmp" / "progress").resolve()
    assert progress.is_dir()
    assert Path(os.environ["NTQ_PROGRESS_DIR"]).resolve() == progress


def test_stale_running_import_is_cleared_on_read(progress_dir, monkeypatch):
    import time

    from core.infra.setup.core.shared import install_progress as ip
    from core.infra.setup.core.shared.install_progress import (
        begin_import_prepare,
        read_import_progress,
    )

    monkeypatch.setattr(ip, "_STALE_RUNNING_SEC", 30)
    begin_import_prepare(detail="准备导入…")
    assert read_import_progress()["running"] is True

    snap = Progress.read("import")
    assert snap is not None
    snap["updated_at"] = int(time.time()) - 120
    for step in snap.get("steps") or []:
        if isinstance(step, dict):
            step["updated_at"] = snap["updated_at"]
    Progress.reset_for_tests()
    # 直接落盘过期快照，模拟进程被杀后残留。
    path = progress_dir / "import.json"
    import json

    path.write_text(json.dumps(snap), encoding="utf-8")

    cleared = read_import_progress()
    assert cleared["running"] is False
    assert cleared["phase"] == ""
    assert cleared["totalTables"] == 0


def test_reconcile_orphan_import_progress(progress_dir):
    from core.infra.setup.core.shared.install_progress import (
        begin_import_prepare,
        read_import_progress,
        reconcile_orphan_import_progress,
    )

    begin_import_prepare()
    assert read_import_progress()["running"] is True
    assert reconcile_orphan_import_progress(live=True) is False
    assert read_import_progress()["running"] is True
    assert reconcile_orphan_import_progress(live=False) is True
    assert read_import_progress()["running"] is False


def test_failed_install_step_stays_on_the_root(progress_dir):
    from core.infra.progress import Progress
    from core.infra.setup.core.shared.install_progress import (
        begin_install_step,
        fail_install,
        open_install,
        pause_install_step,
    )

    open_install(["sys_req_check", "db_connection"], done_ids=["sys_req_check"])
    begin_install_step("db_connection")
    pause_install_step("db_connection")
    paused = Progress.read("install")
    assert paused["steps"][0]["status"] == "completed"
    assert paused["steps"][1]["status"] == "paused"
    assert paused["status"] == "running"

    begin_install_step("db_connection")
    fail_install("db_connection", "连不上\n详情")
    failed = Progress.read("install")
    assert failed["status"] == "failed"
    assert failed["steps"][1]["status"] == "failed"
    assert failed["detail"] == "连不上"
    assert (progress_dir / "install.json").is_file()
