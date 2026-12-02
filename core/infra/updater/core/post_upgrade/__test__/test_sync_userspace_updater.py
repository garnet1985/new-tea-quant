"""sync_userspace_updater：repo_root 优先，异根不写真实 ProjectContext updater。"""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from core.infra.updater.core.post_upgrade.actions.sync_userspace_updater import (
    sync_userspace_updater,
)

pytestmark = pytest.mark.force_run


def test_sync_uses_repo_root_when_not_project_context(tmp_path: Path):
    written: list[Path] = []

    def fake_sync(dest: Path):
        written.append(dest.resolve())
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "pipeline.py").write_text("#x\n", encoding="utf-8")
        return [str(dest / "pipeline.py")]

    with patch(
        "core.infra.updater.core.post_upgrade.actions.sync_userspace_updater.sync_orchestrator",
        side_effect=fake_sync,
    ):
        sync_userspace_updater(tmp_path, {})

    assert len(written) == 1
    assert written[0] == (tmp_path / "userspace" / "system" / "updater").resolve()
    assert (written[0] / "pipeline.py").is_file()
