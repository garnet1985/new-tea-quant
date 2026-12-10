"""series_relation 内部助手薄封装（公开入口是 series_ops）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent.core.code.tools.series_relation.create_series_relation import (
    create_series_relation,
)


@pytest.fixture()
def relations_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "extensions" / "series_relation"
    root.mkdir(parents=True)
    template = tmp_path / "system" / "templates" / "series_relation" / "empty_relation"
    template.mkdir(parents=True)
    (template / "settings.py").write_text(
        "from core.infra.locale import loc\n"
        "settings = {\n"
        '    "meta": {\n'
        '        "key": "empty_relation",\n'
        '        "display_name": loc(\n'
        '            zh_hans="空序列关系",\n'
        '            en="Empty series relation",\n'
        '            default="zh_hans",\n'
        "        ),\n"
        "    },\n"
        '    "series": [\n'
        '        {"data_key": "macro.lpr", "field": "lpr_1_y"},\n'
        '        {"data_key": "macro.lpr", "field": "lpr_5_y"},\n'
        "    ],\n"
        '    "normalize": "zscore",\n'
        '    "fill": "none",\n'
        '    "analyze": True,\n'
        "}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_series_relation_root",
        lambda: root,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_series_relation_scaffold_template",
        lambda: template,
    )
    return root


def test_agent_create_series_relation(relations_root: Path) -> None:
    created = create_series_relation({"key": "agent_rel"})
    assert created.get("ok") is True, created
    text = (relations_root / "agent_rel" / "settings.py").read_text(encoding="utf-8")
    assert '"key": "agent_rel"' in text
    assert '"display_name": "agent_rel"' in text
