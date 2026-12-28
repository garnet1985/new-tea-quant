"""UserContractOps：userspace scaffold + data_keys + validate。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.infra.module_manager.contracts import ModuleRecord
from core.modules.data_contract import ContractIssuer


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
def contract_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    mod_root = tmp_path / "modules" / "demo_ext"
    mod_root.mkdir(parents=True)
    root_mod = mod_root / "core" / "data_contract"
    example = (
        tmp_path / "system" / "templates" / "data_contract" / "contract_example"
    )
    example.mkdir(parents=True)
    (example / "declaration.py").write_text(
        "MY_CUSTOM_DATA_DECLARATION = {}\n",
        encoding="utf-8",
    )
    (example / "contract.py").write_text(
        "from core.modules.data_contract.contracts import BaseContract\n"
        "class MyCustomContract(BaseContract):\n"
        "    def load(self, params):\n"
        "        return []\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_data_contract_scaffold_template",
        lambda: example,
    )
    rec = _rec("demo_ext", mod_root)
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
    return {"root": root_mod, "template": example, "mod_root": mod_root}


def test_scaffold_user_contract(contract_env: dict[str, Path]) -> None:
    out = ContractIssuer.scaffold_user_contract(
        module="demo_ext",
        key="my_feed",
        data_key="my.feed.data",
        display_name="我的 feed",
    )
    assert out.get("ok") is True, out
    dest = contract_env["root"] / "my_feed"
    text = (dest / "declaration.py").read_text(encoding="utf-8")
    assert "MY_FEED_DATA_DECLARATION" in text
    assert '"key": \'my.feed.data\'' in text or '"key": "my.feed.data"' in text
    assert "MyFeedContract" in (dest / "contract.py").read_text(encoding="utf-8")
    assert out.get("const_name") == "MY_FEED_DATA"


def test_scaffold_rejects_template_name(contract_env: dict[str, Path]) -> None:
    out = ContractIssuer.scaffold_user_contract(module="demo_ext", key="contract_example")
    assert out.get("ok") is False


def test_register_and_validate_without_reload(
    contract_env: dict[str, Path],
) -> None:
    created = ContractIssuer.scaffold_user_contract(
        module="demo_ext",
        key="alpha",
        data_key="user.alpha.data",
    )
    assert created.get("ok") is True, created

    registered = ContractIssuer.apply_user_data_key(
        const_name="USER_ALPHA_DATA",
        data_key="user.alpha.data",
        key="alpha",
    )
    assert registered.get("ok") is True, registered
    keys_text = (contract_env["root"] / "data_keys.py").read_text(encoding="utf-8")
    assert "USER_ALPHA_DATA" in keys_text
    assert "user.alpha.data" in keys_text

    checked = ContractIssuer.validate_user_contract(key="alpha", reload=False)
    assert checked.get("ok") is True, checked
    assert checked.get("data_key") == "user.alpha.data"
