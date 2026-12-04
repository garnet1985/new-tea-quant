"""语意 upgrade plan：过滤、coalesce、settings 改写。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_ORCH = Path(__file__).resolve().parent.parent


def _load():
    path = _ORCH / "upgrade_plan.py"
    upd = str(_ORCH)
    if upd not in sys.path:
        sys.path.insert(0, upd)
    name = "ntq_updater_upgrade_plan_test"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_filter_plans_window():
    up = _load()
    plans = [
        up.parse_plan_dict({"id": "a", "to_version": "0.5.0", "fast": [], "slow": []}),
        up.parse_plan_dict({"id": "b", "to_version": "0.6.0", "fast": [], "slow": []}),
        up.parse_plan_dict({"id": "c", "to_version": "0.6.1", "fast": [], "slow": []}),
        up.parse_plan_dict(
            {
                "id": "d",
                "to_version": "0.7.0",
                "from_version": "0.6.5",
                "fast": [],
                "slow": [],
            }
        ),
    ]
    got = up.filter_plans_for_upgrade(plans, old_version="0.5.0", new_version="0.6.1")
    assert [p.id for p in got] == ["b", "c"]


def test_coalesce_slow_keeps_last_and_non_coalesce():
    up = _load()
    ops = [
        up.PlanOp("renew_data_key", {"op": "renew_data_key", "data_key": "kline"}),
        up.PlanOp(
            "renew_data_key",
            {"op": "renew_data_key", "data_key": "kline", "note": "second"},
        ),
        up.PlanOp(
            "renew_data_key",
            {"op": "renew_data_key", "data_key": "other", "non_coalesce": True},
        ),
        up.PlanOp("renew_data_key", {"op": "renew_data_key", "data_key": "macro"}),
    ]
    merged = up.coalesce_slow_ops(ops)
    # non_coalesce flushed mid-way: first bucket kline (last), then nc other, then macro
    keys = [m.coalesce_key() for m in merged]
    assert keys.count("kline") == 1
    assert "other" in keys
    assert "macro" in keys
    kline_op = next(m for m in merged if m.coalesce_key() == "kline")
    assert kline_op.raw.get("note") == "second"


def test_skip_equals_sequential_coalesce_for_renew_keys():
    """跳级合并 ≡ 逐级合并后的 key 集合（可 coalesce 的 renew）。"""
    up = _load()

    def plans_for(versions):
        out = []
        for ver in versions:
            out.append(
                up.PlanOp(
                    "renew_data_key",
                    {"op": "renew_data_key", "data_key": "stock_klines"},
                )
            )
            out.append(
                up.PlanOp(
                    "renew_data_key",
                    {"op": "renew_data_key", "data_key": f"extra_{ver}"},
                )
            )
        return out

    sequential = []
    for ver in ("0.6.0", "0.6.1", "0.6.2"):
        sequential = up.coalesce_slow_ops(sequential + plans_for([ver]))

    jumped = up.coalesce_slow_ops(plans_for(("0.6.0", "0.6.1", "0.6.2")))
    assert sorted(o.coalesce_key() for o in sequential) == sorted(
        o.coalesce_key() for o in jumped
    )


def test_settings_key_delete_and_rename(tmp_path: Path):
    up = _load()
    strat = tmp_path / "userspace" / "strategies" / "demo"
    strat.mkdir(parents=True)
    settings = strat / "settings.py"
    settings.write_text(
        "# header keep\n"
        "settings = {\n"
        "    'fees': {'commission': 0.1},\n"
        "    'simulation': {'old': 1, 'keep': 2},\n"
        "}\n"
        "\n"
        "def helper():\n"
        "    return 1\n",
        encoding="utf-8",
    )

    up._rewrite_settings_files(
        tmp_path,
        globs=["userspace/strategies/**/settings.py"],
        mutator=lambda d: up._dict_delete(d, "fees"),
    )
    up._rewrite_settings_files(
        tmp_path,
        globs=["userspace/strategies/**/settings.py"],
        mutator=lambda d: up._dict_move(
            d, "simulation.old", "simulation.new", delete_src=True
        ),
    )
    text = settings.read_text(encoding="utf-8")
    assert "# header keep" in text
    assert "def helper():" in text
    ns: dict = {}
    exec(text, ns, ns)
    assert "fees" not in ns["settings"]
    assert ns["settings"]["simulation"]["new"] == 1
    assert "old" not in ns["settings"]["simulation"]
    assert ns["settings"]["simulation"]["keep"] == 2
    assert ns["helper"]() == 1


def test_settings_non_literal_skipped_not_fatal(tmp_path: Path):
    """非字面量 settings：跳过该文件，不连坐；字面量文件仍改写。"""
    up = _load()
    bad = tmp_path / "userspace" / "strategies" / "bad"
    good = tmp_path / "userspace" / "strategies" / "good"
    bad.mkdir(parents=True)
    good.mkdir(parents=True)
    (bad / "settings.py").write_text("X = 1\nsettings = {'fees': X}\n", encoding="utf-8")
    (good / "settings.py").write_text("settings = {'fees': 1, 'keep': 2}\n", encoding="utf-8")

    up._rewrite_settings_files(
        tmp_path,
        globs=["userspace/strategies/**/settings.py"],
        mutator=lambda d: up._dict_delete(d, "fees"),
    )
    assert "fees" in (bad / "settings.py").read_text(encoding="utf-8")
    ns: dict = {}
    exec((good / "settings.py").read_text(encoding="utf-8"), ns, ns)
    assert "fees" not in ns["settings"]
    assert ns["settings"]["keep"] == 2


def test_settings_with_loc_can_rename(tmp_path: Path):
    """含 loc() 的 settings 可自动 rename/delete，且 loc 调用保留。"""
    up = _load()
    strat = tmp_path / "userspace" / "strategies" / "demo"
    strat.mkdir(parents=True)
    settings = strat / "settings.py"
    settings.write_text(
        "from core.infra.locale import loc\n"
        "\n"
        "settings = {\n"
        "    'meta': {\n"
        "        'display_name': loc(zh_hans='中', en='EN', default='zh_hans'),\n"
        "        'old_key': loc(zh_hans='旧', en='Old', default='zh_hans'),\n"
        "    },\n"
        "    'fees': {'commission': 0.1},\n"
        "}\n",
        encoding="utf-8",
    )

    up._rewrite_settings_files(
        tmp_path,
        globs=["userspace/strategies/**/settings.py"],
        mutator=lambda d: up._dict_move(
            d, "meta.old_key", "meta.new_key", delete_src=True
        ),
    )
    up._rewrite_settings_files(
        tmp_path,
        globs=["userspace/strategies/**/settings.py"],
        mutator=lambda d: up._dict_delete(d, "fees"),
    )
    text = settings.read_text(encoding="utf-8")
    assert "from core.infra.locale import loc" in text
    assert "old_key" not in text
    assert "new_key" in text
    assert "loc(" in text
    assert "fees" not in text
    ns: dict = {}
    exec(text, ns, ns)
    from core.infra.locale.localized_text import LocalizedText

    assert isinstance(ns["settings"]["meta"]["display_name"], LocalizedText)
    assert isinstance(ns["settings"]["meta"]["new_key"], LocalizedText)
    assert "old_key" not in ns["settings"]["meta"]
    assert "fees" not in ns["settings"]


def test_slow_op_id_scoped_by_new_version():
    up = _load()
    op = up.PlanOp("renew_data_key", {"op": "renew_data_key", "data_key": "kline"})
    a = up.slow_op_idempotency_id("0.6.1", op)
    b = up.slow_op_idempotency_id("0.7.0", op)
    assert a != b
    assert a.startswith("slow::0.6.1::kline::")
    assert b.startswith("slow::0.7.0::kline::")


def test_skip_slow_renew_does_not_mark_plans_with_slow(tmp_path: Path, monkeypatch):
    up = _load()
    plans_dir = tmp_path / "core" / "infra" / "updater" / "upgrade_plans"
    plans_dir.mkdir(parents=True)
    (plans_dir / "0.6.1__x.yaml").write_text(
        "id: p1\nto_version: '0.6.1'\nfast: []\nslow:\n  - op: renew_data_key\n    data_key: k\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("NTQ_UPDATE_SKIP_SLOW_RENEW", "1")
    monkeypatch.setattr(up.helper, "update_bundle_dir", lambda _r: tmp_path / "upd")
    # renew 不应被调用
    monkeypatch.setattr(up, "_run_slow_op", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no slow")))
    result = up.run_plans(tmp_path, old_version="0.6.0", new_version="0.6.1")
    assert "p1" not in result.plans_applied
    log = up.load_applied_log(tmp_path)
    assert "p1" not in log["plan_ids"]


def test_unknown_op_rejected():
    up = _load()
    try:
        up.parse_plan_dict(
            {
                "id": "x",
                "to_version": "1.0.0",
                "fast": [{"op": "not_a_real_op"}],
            }
        )
        assert False, "expected error"
    except up.UpgradePlanError as exc:
        assert "未知 fast op" in str(exc)
