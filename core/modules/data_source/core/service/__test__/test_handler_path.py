"""handler 简写落到 mapping 所在的内容根。"""

from pathlib import Path

import pytest

from core.modules.data_source.core.service.manager_helper import DataSourceManagerHelper

pytestmark = pytest.mark.force_run


def test_short_handler_path_uses_mapping_root(tmp_path: Path, monkeypatch) -> None:
    root = tmp_path / "userspace" / "extension" / "data_source"
    root.mkdir(parents=True)
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_userspace_root",
        staticmethod(lambda: tmp_path / "userspace"),
    )
    path = DataSourceManagerHelper._normalize_handler_path(
        "stock_klines.KlineHandler",
        root,
    )
    assert path == (
        "userspace.extension.data_source.handlers.stock_klines.KlineHandler"
    )


def test_short_handler_path_requires_content_root() -> None:
    with pytest.raises(ValueError, match="缺少内容根"):
        DataSourceManagerHelper._normalize_handler_path("stock_klines.KlineHandler")
