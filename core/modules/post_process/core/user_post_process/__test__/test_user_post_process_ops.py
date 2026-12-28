"""UserPostProcessOps：scaffold adapter + post_processor（写入 custom 模块）。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.infra.module_manager.contracts import ModuleRecord
from core.modules.post_process import PostProcess


def _rec(name: str, root: Path) -> ModuleRecord:
    return ModuleRecord(
        name=name,
        package="custom",
        group="tools",
        version="0.1.0",
        min_compatible_core="0.6.0",
        description="",
        display_title=None,
        root=root,
        enabled=True,
        can_disable=True,
        health="ok",
    )


@pytest.fixture()
def pp_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    mod_root = tmp_path / "modules" / "demo_ext"
    mod_root.mkdir(parents=True)
    adapters = mod_root / "core" / "adapters"
    processors = mod_root / "core" / "post_processors"

    tmpl_root = tmp_path / "system" / "templates" / "post_process"
    tmpl_a = tmpl_root / "empty_adapter"
    tmpl_p = tmpl_root / "empty_post_processor"
    tmpl_a.mkdir(parents=True)
    tmpl_p.mkdir(parents=True)
    (tmpl_a / "adapter.py").write_text(
        "from core.modules.post_process.contracts import BaseAdapter, ScanSessionReport\n"
        "from typing import Any, Dict\n"
        "class EmptyAdapter(BaseAdapter):\n"
        "    def run(self, session: ScanSessionReport, config: Dict[str, Any], deps: Dict[str, Any]):\n"
        "        return None\n",
        encoding="utf-8",
    )
    (tmpl_a / "settings.py").write_text(
        'settings = {"display_name": "空"}\n',
        encoding="utf-8",
    )
    (tmpl_p / "post_processor.json").write_text(
        json.dumps(
            {
                "key": "empty_post_processor",
                "name": "空",
                "is_enabled": False,
                "adapters": {},
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    rec = _rec("demo_ext", mod_root)
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_adapter_scaffold_template",
        lambda: tmpl_a,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_post_processor_scaffold_template",
        lambda: tmpl_p,
    )
    monkeypatch.setattr(
        "core.infra.module_manager.ModuleManager.get",
        staticmethod(lambda name: rec if name == "demo_ext" else None),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.ModuleManager.list_active",
        staticmethod(lambda: [rec]),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.ModuleManager.list_active_code_modules",
        staticmethod(lambda: [rec]),
    )
    return {
        "mod_root": mod_root,
        "adapters": adapters,
        "processors": processors,
    }


def test_scaffold_defaults_to_extension(
    pp_env: dict[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    extension = tmp_path / "extension"
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_extension_root",
        staticmethod(lambda: extension),
    )
    out = PostProcess.scaffold_user_adapter(name="x", module="")
    assert out.get("ok") is True, out
    assert (extension / "adapters" / "x" / "adapter.py").is_file()


def test_scaffold_adapter(pp_env: dict[str, Path]) -> None:
    out = PostProcess.scaffold_user_adapter(
        name="my_notify", module="demo_ext", display_name="通知"
    )
    assert out.get("ok") is True, out
    text = (pp_env["adapters"] / "my_notify" / "adapter.py").read_text(encoding="utf-8")
    assert "MyNotifyAdapter" in text
    assert "EmptyAdapter" not in text


def test_scaffold_and_write_processor(pp_env: dict[str, Path]) -> None:
    created = PostProcess.scaffold_user_post_processor(
        key="my_pipe",
        module="demo_ext",
        adapter_name="my_notify",
    )
    assert created.get("ok") is True, created
    path = pp_env["processors"] / "my_pipe" / "post_processor.json"
    assert path.is_file()
    assert "my_notify" in path.read_text(encoding="utf-8")

    written = PostProcess.write_user_post_processor(
        key="my_pipe",
        json_body=json.dumps(
            {
                "key": "wrong",
                "name": "管线",
                "is_enabled": False,
                "adapters": {"my_notify": {"config": {}}},
            },
            ensure_ascii=False,
        ),
    )
    assert written.get("ok") is True, written
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["key"] == "my_pipe"


def test_validate_adapter_with_mock(
    pp_env: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert (
        PostProcess.scaffold_user_adapter(name="ok_ad", module="demo_ext").get("ok")
        is True
    )
    from core.modules.post_process.core import adapter_validator as av

    monkeypatch.setattr(
        av.AdapterValidator,
        "validate",
        staticmethod(lambda _name: (True, "")),
    )
    checked = PostProcess.validate_user_adapter(name="ok_ad")
    assert checked.get("ok") is True, checked
