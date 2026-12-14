"""策略计划：新想法写成关闭的 draft_，已有策略只读 settings 出确认卡。

用户说清的条件先收成设置字段。草稿立刻写入 settings.py；已有策略只叠在确认卡上，确认后才写回。
"""

from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from core.infra.project_context import ProjectContext
from core.modules.agent.core.infra.present.debug_templates import load_display_template

_DRAFT_PREFIX = "draft_"
_ALLOC = {
    "equal_capital": "等额资金",
    "equal_shares": "等额股数",
    "kelly": "凯利公式",
    "custom": "自定义",
}
_HOLD_MODES = frozenset({"open_day", "trading_day", "natural_day"})
_UNIVERSE = frozenset({"全市场", "采样"})
_BLANK_NAMES = frozenset({"空白策略模板", "空白策略", "空白", "Empty strategy template", "未命名策略"})
_PLACEHOLDER_ENTRIES = frozenset({
    "在 is_opportunity 中实现入场条件",
    "Implement entry conditions in is_opportunity",
})
_PATCH_PROMPT = (
    "把用户这句话里已经说清的策略条件收成 JSON 对象。没说的条件不要写，不要照抄当前设置。\n"
    "display_name 每次都要给：不超过 12 个字的中文策略名，概括想法，不要用用户的整句，不要用空白模板。\n"
    "若当前目录名去掉 draft_ 后不是字母开头，再给 key：小写英文，字母开头，只含字母、数字、下划线。\n"
    "只允许这些键：\n"
    "display_name：短中文名。\n"
    "key：目录名。\n"
    "entry：字符串数组，入场条件用用户的原话。\n"
    "stop_loss：止损比例，8% 写成 -0.08。\n"
    "take_profit：数组，每项含 ratio；清仓写 close_invest true，卖出一部分写 exit_ratio。\n"
    "hold_days：最长持有天数，整数。\n"
    "hold_mode：open_day、trading_day、natural_day 之一。\n"
    "start_date、end_date：YYYY-MM-DD。\n"
    "initial_capital：初始资金，数字。\n"
    "allocation：equal_capital、equal_shares、kelly、custom 之一。\n"
    "data_key：数据表 key。\n"
    "tags：字符串数组。\n"
    "universe：全市场 或 采样。\n"
    "只输出 JSON，不要解释。"
)


def is_draft_key(key: str) -> bool:
    leaf = str(key or "").strip().strip("/").split("/")[-1]
    return leaf.startswith(_DRAFT_PREFIX) and len(leaf) > len(_DRAFT_PREFIX)


def strategy_folder(key: str) -> Optional[Path]:
    text = str(key or "").strip().strip("/")
    if not text:
        return None
    from core.modules.strategy.core.services.artifact_ops.ops import StrategyArtifactOps

    try:
        folder, _relative = StrategyArtifactOps._folder_for_key(text)
    except ValueError:
        return None
    if (folder / "settings.py").is_file():
        return folder
    return None


def load_settings(key: str) -> Dict[str, Any]:
    folder = strategy_folder(key)
    if folder is None:
        return {}
    return _load_settings_file(folder / "settings.py")


def plan_card(key: str, settings: Optional[Mapping[str, Any]] = None) -> str:
    """用这份策略的 settings 填策略计划卡。读不到设置则空字符串。"""
    loaded = dict(settings) if isinstance(settings, Mapping) and settings else load_settings(key)
    settings = loaded
    if not settings:
        return ""
    template = load_display_template("测试策略计划")
    if not template:
        return ""
    meta = settings.get("meta") if isinstance(settings.get("meta"), dict) else {}
    name = _shown_name(meta, key)
    text = template.replace("{策略名}", name)
    text = text.replace("{key}", str(meta.get("key") or key))
    text = _replace_block(text, "- {入场条件}", _entry_lines(meta))
    text = _replace_line(text, "- {全市场} ｜ {采样} ｜ {板块}", _universe_line(settings))
    text = _replace_line(text, "{开始日期} 至 {结束日期}", _dates(settings))
    text = _replace_block(text, "- {止盈}", _goal_lines(settings, "take_profit"))
    text = _replace_block(text, "- {止损}", _goal_lines(settings, "stop_loss"))
    text = _replace_line(text, "最长持有时间：{持有天数}个交易日｜自然日", _hold_line(settings))
    text = _replace_marked(text, "{数据}", _data_lines(settings))
    tags = _tag_lines(settings)
    if tags:
        text = _replace_block(text, "- {标签}", tags)
    else:
        text = _drop_section(text, "#### 使用标签")
    text = _replace_risk(text, settings)
    capital, mode = _capital(settings)
    text = text.replace("初始资金 {初始资金}", f"初始资金 {capital}" if capital else "初始资金 {初始资金}")
    text = text.replace("选股方式 {选股方式}", f"选股方式 {mode}" if mode else "选股方式 {选股方式}")
    return text


def normalize_plan_patch(raw: Any) -> Dict[str, Any]:
    """只留下计划卡会用到的字段。不合类型的键丢掉。"""
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, Any] = {}
    name = _text(raw.get("display_name"))[:12]
    if name and name not in _BLANK_NAMES and name not in _PLACEHOLDER_ENTRIES:
        out["display_name"] = name
    machine_key = _plan_key(raw.get("key"))
    if machine_key:
        out["key"] = machine_key
    entry = raw.get("entry")
    if isinstance(entry, str):
        entry = [entry]
    if isinstance(entry, list):
        lines = [_text(item)[:200] for item in entry if _text(item)]
        if lines:
            out["entry"] = lines[:8]
    stop = _ratio(raw.get("stop_loss"), negative=True)
    if stop is not None:
        out["stop_loss"] = stop
    stages = _take_profit(raw.get("take_profit"))
    if stages:
        out["take_profit"] = stages
    days = raw.get("hold_days")
    if isinstance(days, (int, float)) and not isinstance(days, bool) and int(days) > 0:
        out["hold_days"] = int(days)
    mode = str(raw.get("hold_mode") or "").strip()
    if mode in _HOLD_MODES:
        out["hold_mode"] = mode
    for date_key in ("start_date", "end_date"):
        day = _date(raw.get(date_key))
        if day:
            out[date_key] = day
    capital = raw.get("initial_capital")
    if isinstance(capital, (int, float)) and not isinstance(capital, bool) and float(capital) > 0:
        out["initial_capital"] = float(capital)
    allocation = str(raw.get("allocation") or "").strip()
    if allocation in _ALLOC:
        out["allocation"] = allocation
    data_key = str(raw.get("data_key") or "").strip()[:120]
    if data_key:
        out["data_key"] = data_key
    tags = raw.get("tags")
    if isinstance(tags, str):
        tags = [tags]
    if isinstance(tags, list):
        names = [str(item).strip()[:80] for item in tags if str(item).strip()]
        if names:
            out["tags"] = names[:8]
    universe = str(raw.get("universe") or "").strip()
    if universe in _UNIVERSE:
        out["universe"] = universe
    return out


def merge_plan_patch(settings: Mapping[str, Any], patch: Mapping[str, Any]) -> Dict[str, Any]:
    """把计划字段叠进 settings。没提到的块保持原样。"""
    merged = _plain(settings)
    if not isinstance(merged, dict):
        merged = {}
    clean = normalize_plan_patch(dict(patch))
    meta = merged.setdefault("meta", {})
    if not isinstance(meta, dict):
        meta = {}
        merged["meta"] = meta
    if clean.get("display_name"):
        meta["display_name"] = clean["display_name"]
    if clean.get("entry"):
        details = meta.setdefault("details", {})
        if not isinstance(details, dict):
            details = {}
            meta["details"] = details
        details["entry"] = list(clean["entry"])
    goal = merged.setdefault("goal", {})
    if not isinstance(goal, dict):
        goal = {}
        merged["goal"] = goal
    if "stop_loss" in clean:
        goal["stop_loss"] = {"stages": [{"ratio": clean["stop_loss"], "close_invest": True}]}
    if clean.get("take_profit"):
        goal["take_profit"] = {"stages": list(clean["take_profit"])}
    if "hold_days" in clean or "hold_mode" in clean:
        expiration = goal.get("expiration") if isinstance(goal.get("expiration"), dict) else {}
        goal["expiration"] = dict(expiration)
        if "hold_days" in clean:
            goal["expiration"]["fixed_window_in_days"] = clean["hold_days"]
        if "hold_mode" in clean:
            goal["expiration"]["mode"] = clean["hold_mode"]
    if clean.get("start_date") or clean.get("end_date"):
        simulation = merged.setdefault("simulation", {})
        if not isinstance(simulation, dict):
            simulation = {}
            merged["simulation"] = simulation
        execution = simulation.get("execution") if isinstance(simulation.get("execution"), dict) else {}
        simulation["execution"] = dict(execution)
        if clean.get("start_date"):
            simulation["execution"]["start_date"] = clean["start_date"]
        if clean.get("end_date"):
            simulation["execution"]["end_date"] = clean["end_date"]
    if "initial_capital" in clean or clean.get("allocation"):
        portfolio = merged.setdefault("portfolio", {})
        if not isinstance(portfolio, dict):
            portfolio = {}
            merged["portfolio"] = portfolio
        if "initial_capital" in clean:
            portfolio["initial_capital"] = clean["initial_capital"]
        if clean.get("allocation"):
            allocation = portfolio.get("allocation") if isinstance(portfolio.get("allocation"), dict) else {}
            portfolio["allocation"] = dict(allocation)
            portfolio["allocation"]["mode"] = clean["allocation"]
    if clean.get("data_key"):
        data = merged.setdefault("data", {})
        if not isinstance(data, dict):
            data = {}
            merged["data"] = data
        base = data.get("base") if isinstance(data.get("base"), dict) else {}
        data["base"] = dict(base)
        data["base"]["data_key"] = clean["data_key"]
    if clean.get("tags"):
        merged["tags"] = list(clean["tags"])
    if clean.get("universe"):
        sampling = merged.get("sampling") if isinstance(merged.get("sampling"), dict) else {}
        merged["sampling"] = dict(sampling)
        merged["sampling"]["use_sampling"] = clean["universe"] == "采样"
    return merged


def apply_plan_patch(key: str, patch: Mapping[str, Any]) -> Dict[str, Any]:
    """把计划字段写入 settings.py，并保持原来的启用状态。"""
    settings = load_settings(key)
    if not settings:
        return {"ok": False, "error": f"读不到设置: {key}"}
    merged = merge_plan_patch(settings, patch)
    merged["is_enabled"] = bool(settings.get("is_enabled"))
    try:
        _write_settings(key, merged)
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "key": key}


def absorb_plan_words(
    key: str,
    text: str,
    *,
    provider_id: str = "",
    prior: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """听用户这句话，叠进计划字段。草稿写入磁盘；已有策略只返回叠好的 settings。"""
    base = load_settings(key)
    if not base:
        return {"ok": False, "error": f"读不到设置: {key}"}
    fresh = plan_patch_from_text(text, provider_id=provider_id, settings=base)
    patch = normalize_plan_patch(dict(prior or {}))
    patch.update(fresh)
    overlay = merge_plan_patch(base, patch)
    overlay["is_enabled"] = bool(base.get("is_enabled"))
    wrote = False
    if is_draft_key(key) and patch:
        try:
            _write_settings(key, overlay)
        except OSError as exc:
            return {"ok": False, "error": str(exc)}
        wrote = True
        renamed = rename_draft(key, str(patch.get("key") or ""))
        if renamed.get("ok") and renamed.get("key"):
            key = str(renamed["key"])
    return {"ok": True, "key": key, "patch": patch, "settings": overlay, "wrote": wrote}


def plan_patch_from_text(
    text: str,
    *,
    provider_id: str = "",
    settings: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """让模型把这句话收成计划字段。没有模型、或收不出来，就返回空。"""
    uttered = str(text or "").strip()
    pid = str(provider_id or "").strip()
    if not uttered or not pid:
        return {}
    from core.modules.agent.core.infra.llm.complete import ask
    from core.modules.agent.core.policy.conf import PRODUCT_PROVIDER_ID

    brief = json.dumps(_brief_settings(settings or {}), ensure_ascii=False)
    try:
        reply = ask(
            [
                {"role": "system", "content": _PATCH_PROMPT},
                {"role": "user", "content": f"当前设置：{brief}\n用户说：{uttered}"},
            ],
            provider_id=pid,
            max_tokens=512,
            ntq_phase="act" if pid == PRODUCT_PROVIDER_ID else "local",
            ntq_intent="present",
        )
    except Exception:
        return {}
    return normalize_plan_patch(_json_object(str(reply or "")))


def open_draft(name: str = "") -> Dict[str, Any]:
    """从空模板建一份关闭的 draft_ 策略。"""
    from core.modules.strategy import Strategy
    from core.modules.strategy.core.services.artifact_ops.ops import StrategyArtifactOps

    leaf = _draft_leaf(name)
    created = Strategy.scaffold_from_template(leaf)
    if not created.get("ok"):
        return created
    try:
        StrategyArtifactOps.set_is_enabled(leaf, False)
    except (OSError, ValueError) as exc:
        return {"ok": False, "error": f"无法关闭草稿: {exc}", "key": leaf}
    return {"ok": True, "key": leaf, "path": created.get("path") or f"strategies/{leaf}"}


def rename_draft(key: str, bare: str) -> Dict[str, Any]:
    """把草稿目录改成 draft_加合法名字。名字不合法或已被占用则保持原样。"""
    text = str(key or "").strip().strip("/")
    leaf = _plan_key(bare)
    if not is_draft_key(text) or not leaf:
        return {"ok": True, "key": text}
    new_key = _DRAFT_PREFIX + leaf
    if new_key == text:
        return {"ok": True, "key": text}
    src = strategy_folder(text)
    if src is None:
        return {"ok": False, "key": text, "error": f"草稿不存在: {text}"}
    if strategy_folder(new_key) is not None or strategy_folder(leaf) is not None:
        return {"ok": True, "key": text}
    dest = src.parent / new_key
    shutil.move(src, dest)
    try:
        _rewrite_meta_key(dest / "settings.py", new_key)
    except (OSError, ValueError) as exc:
        return {"ok": False, "key": new_key, "error": str(exc)}
    return {"ok": True, "key": new_key}


def working_fact_block(session_id: str) -> str:
    """分流用的一行事实：策略名、key、入场。来自设置，不截聊天记录。"""
    from core.modules.agent.core.intents.work.strategy_presence import bound_strategy_key

    key = bound_strategy_key(session_id)
    if not key:
        return ""
    settings = load_settings(key)
    meta = settings.get("meta") if isinstance(settings.get("meta"), dict) else {}
    name = _usable_name(meta) or "未命名"
    entries = [item for item in _entry_texts(meta) if item not in _PLACEHOLDER_ENTRIES]
    entry = "；".join(entries) if entries else "还没有写成规则（空白模板）"
    return f"正在做：\n- 策略名：{name}\n- key：{key}\n- 入场：{entry}"


def working_fact_oneliner(session_id: str) -> str:
    """完成卡片上的一句：策略名（key）：入场。"""
    block = working_fact_block(session_id)
    if not block:
        return ""
    name = key = entry = ""
    for line in block.splitlines():
        if line.startswith("- 策略名："):
            name = line.split("：", 1)[-1].strip()
        elif line.startswith("- key："):
            key = line.split("：", 1)[-1].strip()
        elif line.startswith("- 入场："):
            entry = line.split("：", 1)[-1].strip()
    if not key:
        return ""
    head = f"{name}（{key}）" if name else key
    return f"{head}：{entry}" if entry else head


def trade_logic_gap(key: str) -> str:
    """入场仍是空白模板时，不能开跑。返回给用户看的那句话；能跑则空字符串。"""
    settings = load_settings(key)
    if not settings:
        return ""
    meta = settings.get("meta") if isinstance(settings.get("meta"), dict) else {}
    entries = [item for item in _entry_texts(meta) if item not in _PLACEHOLDER_ENTRIES]
    if entries:
        return ""
    return (
        "这份计划还没有买入卖出条件，入场仍是空白模板，现在执行不会产生任何交易。"
        "请先告诉我入场规则，例如回到三年低点附近就买入。说好之后再执行。"
    )


def ensure_named_draft(key: str, *, provider_id: str = "") -> str:
    """确认前补上短名和合法目录名。日期草稿不会原样拿去当正式名。"""
    text = str(key or "").strip().strip("/")
    if not is_draft_key(text) or strategy_folder(text) is None:
        return text
    settings = load_settings(text)
    meta = settings.get("meta") if isinstance(settings.get("meta"), dict) else {}
    bare = text.split("/")[-1][len(_DRAFT_PREFIX) :]
    needs_name = not _usable_name(meta)
    needs_key = not _machine(bare)
    if not needs_name and not needs_key:
        return text
    entry = _entry_texts(meta)
    patch = plan_patch_from_text(
        entry[0] if entry else "给这个策略起个短名",
        provider_id=provider_id,
        settings=settings,
    )
    if patch:
        merged = merge_plan_patch(settings, patch)
        merged["is_enabled"] = bool(settings.get("is_enabled"))
        try:
            _write_settings(text, merged)
        except OSError:
            patch = {}
    current = text
    wanted = str(patch.get("key") or "")
    if not wanted and needs_key:
        wanted = _legal_bare(bare)
    if wanted:
        renamed = rename_draft(current, wanted)
        if renamed.get("key"):
            current = str(renamed["key"])
    return current


def promote_draft(key: str) -> Dict[str, Any]:
    """去掉 draft_ 前缀。正式名字已存在则不动。"""
    text = str(key or "").strip().strip("/")
    if not is_draft_key(text):
        return {"ok": True, "key": text}
    bare = _legal_bare(text.split("/")[-1][len(_DRAFT_PREFIX) :])
    parent = text.rsplit("/", 1)[0] if "/" in text else ""
    dest_key = f"{parent}/{bare}" if parent else bare
    from core.modules.strategy import Strategy

    if not Strategy.is_valid_path(dest_key):
        return {"ok": False, "error": f"正式名字不合法: {dest_key}"}
    if strategy_folder(dest_key) is not None:
        return {"ok": False, "error": f"正式名字已存在: {dest_key}"}
    src = strategy_folder(text)
    if src is None:
        return {"ok": False, "error": f"草稿不存在: {text}"}
    dest = src.parent / bare
    shutil.move(src, dest)
    try:
        _rewrite_meta_key(dest / "settings.py", bare)
        _set_enabled_flag(dest / "settings.py", True)
    except (OSError, ValueError) as exc:
        return {"ok": False, "error": str(exc), "key": dest_key}
    return {"ok": True, "key": dest_key}


def discard_draft(key: str) -> bool:
    """删掉还没跑过的草稿。已有结果的留下。"""
    text = str(key or "").strip().strip("/")
    if not is_draft_key(text):
        return False
    folder = strategy_folder(text)
    if folder is None or not _unrun(folder):
        return False
    shutil.rmtree(folder, ignore_errors=True)
    return True


def sweep_other_drafts(keep: str = "") -> List[str]:
    """删掉其他还没跑过的 draft_。返回删掉的 key。"""
    kept = str(keep or "").strip().strip("/")
    removed: List[str] = []
    root = ProjectContext.path.get_strategies_root().resolve()
    if not root.is_dir():
        return removed
    settings_files = list(root.rglob("settings.py"))
    for settings in settings_files:
        folder = settings.parent
        try:
            rel = folder.resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        if rel == kept or not is_draft_key(rel):
            continue
        if not _unrun(folder):
            continue
        shutil.rmtree(folder, ignore_errors=True)
        removed.append(rel)
    return removed


def _draft_leaf(name: str) -> str:
    raw = str(name or "").strip().strip("/")
    leaf = raw.split("/")[-1]
    if is_draft_key(leaf) and _machine(leaf[len(_DRAFT_PREFIX) :]):
        return leaf
    if leaf and _machine(leaf) and not is_draft_key(leaf):
        return _DRAFT_PREFIX + leaf
    return _DRAFT_PREFIX + "s_" + uuid.uuid4().hex[:8]


def _set_enabled_flag(path: Path, enabled: bool) -> None:
    text = path.read_text(encoding="utf-8")
    target = "True" if enabled else "False"
    new_text, count = re.subn(
        r"(['\"]is_enabled['\"]\s*:\s*)(True|False)",
        rf"\g<1>{target}",
        text,
        count=1,
    )
    if count != 1:
        raise ValueError(f"无法写入 is_enabled：{target}")
    path.write_text(new_text, encoding="utf-8")


def _rewrite_meta_key(path: Path, key: str) -> None:
    text = path.read_text(encoding="utf-8")
    new_text, count = re.subn(
        r"(['\"]key['\"]\s*:\s*['\"])[^'\"]*(['\"])",
        lambda match: match.group(1) + key + match.group(2),
        text,
        count=1,
    )
    if count != 1:
        raise ValueError(f"无法写入 meta.key：{key}")
    path.write_text(new_text, encoding="utf-8")


def _plan_key(value: Any) -> str:
    text = str(value or "").strip().strip("/")
    leaf = text.split("/")[-1]
    if leaf.startswith(_DRAFT_PREFIX):
        leaf = leaf[len(_DRAFT_PREFIX) :]
    return leaf if _machine(leaf) else ""


def _legal_bare(bare: str) -> str:
    text = str(bare or "").strip()
    if _machine(text):
        return text
    prefixed = "s_" + text
    if _machine(prefixed):
        return prefixed
    return "s_" + uuid.uuid4().hex[:8]


def _machine(text: str) -> bool:
    from core.modules.strategy.core.services.discovery.path_rules import StrategyPathRules

    return StrategyPathRules.is_machine_readable_path(text)


def _unrun(folder: Path) -> bool:
    results = folder / "results"
    if not results.exists():
        return True
    return not any(path.is_file() for path in results.rglob("*"))


def _load_settings_file(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        from core.infra.discovery import Discovery

        loaded = Discovery.file.load_python_config(path, var_name="settings")
    except Exception:
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _write_settings(key: str, settings: Mapping[str, Any]) -> None:
    folder = strategy_folder(key)
    if folder is None:
        raise OSError(f"策略不存在: {key}")
    from core.modules.strategy.core.services.artifact_ops.ops import StrategyArtifactOps

    body = "settings = " + StrategyArtifactOps._literal(_plain(settings)) + "\n"
    (folder / "settings.py").write_text(body, encoding="utf-8")


def _plain(value: Any) -> Any:
    resolve = getattr(value, "resolve", None)
    if callable(resolve) and not isinstance(value, (str, dict, list)):
        try:
            return str(resolve())
        except Exception:
            return _text(value)
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return _text(value)


def _ratio(value: Any, *, negative: bool) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if number == 0:
        return None
    if abs(number) > 1:
        number = number / 100.0
    return -abs(number) if negative else abs(number)


def _take_profit(raw: Any) -> List[Dict[str, Any]]:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        raw = [{"ratio": raw, "close_invest": True}]
    if not isinstance(raw, list):
        return []
    stages: List[Dict[str, Any]] = []
    for item in raw:
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            item = {"ratio": item, "close_invest": True}
        if not isinstance(item, dict):
            continue
        ratio = _ratio(item.get("ratio"), negative=False)
        if ratio is None:
            continue
        stage: Dict[str, Any] = {"ratio": ratio}
        if item.get("close_invest") is True:
            stage["close_invest"] = True
        else:
            exit_ratio = _ratio(item.get("exit_ratio"), negative=False)
            if exit_ratio:
                stage["exit_ratio"] = exit_ratio
        stages.append(stage)
    return stages


def _date(value: Any) -> str:
    text = str(value or "").strip()
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        return ""
    digits = text[:4] + text[5:7] + text[8:]
    if len(digits) == 8 and digits.isdigit():
        return text
    return ""


def _brief_settings(settings: Mapping[str, Any]) -> Dict[str, Any]:
    plain = _plain(settings)
    if not isinstance(plain, dict):
        return {}
    meta = plain.get("meta") if isinstance(plain.get("meta"), dict) else {}
    details = meta.get("details") if isinstance(meta.get("details"), dict) else {}
    goal = plain.get("goal") if isinstance(plain.get("goal"), dict) else {}
    stop = goal.get("stop_loss") if isinstance(goal.get("stop_loss"), dict) else {}
    stages = stop.get("stages") if isinstance(stop.get("stages"), list) else []
    first = stages[0].get("ratio") if stages and isinstance(stages[0], dict) else None
    return {
        "display_name": _text(meta.get("display_name")),
        "entry": details.get("entry") if isinstance(details.get("entry"), list) else [],
        "stop_loss": first,
    }


def _json_object(text: str) -> Dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        value = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        return str(value.get("zh_hans") or value.get("default") or value.get("en") or "").strip()
    zh = getattr(value, "zh_hans", None)
    if isinstance(zh, str) and zh.strip():
        return zh.strip()
    return str(value).strip()


def _entry_lines(meta: Mapping[str, Any]) -> List[str]:
    return [f"- {item}" for item in _entry_texts(meta)]


def _usable_name(meta: Mapping[str, Any]) -> str:
    name = _text(meta.get("display_name") or meta.get("name"))
    if not name or name in _BLANK_NAMES or name in _PLACEHOLDER_ENTRIES:
        return ""
    entry = _entry_texts(meta)
    if entry and name == entry[0]:
        return ""
    return name


def _shown_name(meta: Mapping[str, Any], key: str) -> str:
    return _usable_name(meta) or "未命名"


def _entry_texts(meta: Mapping[str, Any]) -> List[str]:
    details = meta.get("details") if isinstance(meta.get("details"), dict) else {}
    raw = details.get("entry")
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    return [_text(item) for item in raw if _text(item)]


def _universe_line(settings: Mapping[str, Any]) -> str:
    data = settings.get("data") if isinstance(settings.get("data"), dict) else {}
    filt = data.get("stock_list_filter") if isinstance(data.get("stock_list_filter"), dict) else {}
    parts: List[str] = []
    for label, field in (("板块", "board"), ("行业", "industry"), ("地域", "area"), ("市场", "market")):
        values = filt.get(field)
        if isinstance(values, list):
            names = [str(item).strip() for item in values if str(item).strip()]
            if names:
                parts.append(f"{label} {'、'.join(names)}")
    sampling = settings.get("sampling") if isinstance(settings.get("sampling"), dict) else {}
    if sampling.get("use_sampling"):
        parts.append("采样")
    if not parts:
        return "- 全市场"
    return "- " + " ｜ ".join(parts)


def _dates(settings: Mapping[str, Any]) -> str:
    simulation = settings.get("simulation") if isinstance(settings.get("simulation"), dict) else {}
    execution = simulation.get("execution") if isinstance(simulation.get("execution"), dict) else {}
    start = str(execution.get("start_date") or "").strip()
    end = str(execution.get("end_date") or "").strip()
    if not start and not end:
        return "有数据的全部时间"
    return f"{start or '有数据起'} 至 {end or '至今'}"


def _goal_lines(settings: Mapping[str, Any], name: str) -> List[str]:
    goal = settings.get("goal") if isinstance(settings.get("goal"), dict) else {}
    block = goal.get(name) if isinstance(goal.get(name), dict) else {}
    stages = block.get("stages") if isinstance(block.get("stages"), list) else []
    lines: List[str] = []
    for stage in stages:
        if not isinstance(stage, dict):
            continue
        try:
            ratio = float(stage.get("ratio"))
        except (TypeError, ValueError):
            continue
        pct = f"{abs(ratio) * 100:g}%"
        if stage.get("close_invest"):
            lines.append(f"- {pct} 清仓")
        else:
            try:
                exit_ratio = float(stage.get("exit_ratio"))
            except (TypeError, ValueError):
                exit_ratio = 0
            if exit_ratio:
                lines.append(f"- {pct} 卖出 {exit_ratio * 100:g}%")
            else:
                lines.append(f"- {pct}")
    return lines


def _hold_line(settings: Mapping[str, Any]) -> str:
    goal = settings.get("goal") if isinstance(settings.get("goal"), dict) else {}
    expiration = goal.get("expiration") if isinstance(goal.get("expiration"), dict) else {}
    days = expiration.get("fixed_window_in_days")
    if days in (None, ""):
        return "最长持有时间：{持有天数}个交易日｜自然日"
    mode = str(expiration.get("mode") or "open_day")
    label = {"open_day": "开市日", "trading_day": "交易日", "natural_day": "自然日"}.get(mode, mode)
    return f"最长持有时间：{days}个{label}"


def _data_lines(settings: Mapping[str, Any]) -> List[str]:
    data = settings.get("data") if isinstance(settings.get("data"), dict) else {}
    base = data.get("base") if isinstance(data.get("base"), dict) else {}
    key = str(base.get("data_key") or "").strip()
    lines: List[str] = []
    if key:
        names = _indicator_names(base.get("indicators"))
        suffix = f"（含{'、'.join(names)}）" if names else ""
        lines.append(f"- {key}{suffix}")
    required = data.get("required")
    if isinstance(required, list):
        lines.extend(f"- {str(item).strip()}" for item in required if str(item).strip())
    return lines


def _indicator_names(raw: Any) -> List[str]:
    if isinstance(raw, str) and raw.strip():
        return [raw.strip()]
    if not isinstance(raw, list):
        return []
    names: List[str] = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            names.append(item.strip())
        elif isinstance(item, dict):
            name = _text(item.get("name") or item.get("key") or item.get("id"))
            if name:
                names.append(name)
    return names


def _tag_lines(settings: Mapping[str, Any]) -> List[str]:
    raw = settings.get("tags")
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    return [f"- {str(item).strip()}" for item in raw if str(item).strip()]


def _drop_section(text: str, heading: str) -> str:
    rows = text.splitlines()
    start = next((i for i, line in enumerate(rows) if line.strip() == heading), None)
    if start is None:
        return text
    end = start + 1
    while end < len(rows) and not rows[end].startswith("#"):
        end += 1
    return "\n".join([*rows[:start], *rows[end:]])


def _risk_lines(settings: Mapping[str, Any]) -> List[str]:
    simulation = settings.get("simulation") if isinstance(settings.get("simulation"), dict) else {}
    risk = simulation.get("risk_control") if isinstance(simulation.get("risk_control"), dict) else {}
    skip = _status_tags(risk.get("skip_enter_when"))
    force = _status_tags(risk.get("force_exit_when"))
    if "st" in skip or "star_st" in skip:
        enter = "- 不投资 ST"
    elif risk:
        enter = "- 不限制 ST"
    else:
        enter = "- 未限制 ST"
    if "st" in force or "star_st" in force:
        held = "- 股票变成 ST 立刻清仓"
    else:
        held = "- 持仓变 ST 不自动清仓"
    return [enter, held]


def _status_tags(raw: Any) -> List[str]:
    if not isinstance(raw, list):
        return []
    tags: List[str] = []
    for item in raw:
        if isinstance(item, dict):
            tag = str(item.get("status") or item.get("name") or "").strip().lower()
        else:
            tag = str(item or "").strip().lower()
        if tag:
            tags.append(tag)
    return tags


def _replace_marked(text: str, mark: str, lines: List[str]) -> str:
    if not lines:
        return text
    rows = text.splitlines()
    indexes = [i for i, line in enumerate(rows) if mark in line]
    if not indexes:
        return text
    start, end = indexes[0], indexes[-1] + 1
    return "\n".join([*rows[:start], *lines, *rows[end:]])


def _replace_risk(text: str, settings: Mapping[str, Any]) -> str:
    rows = text.splitlines()
    start = next((i for i, line in enumerate(rows) if "{不投资ST}" in line), None)
    if start is None:
        return text
    end = start + 1
    if end < len(rows) and "ST" in rows[end]:
        end += 1
    return "\n".join([*rows[:start], *_risk_lines(settings), *rows[end:]])


def _capital(settings: Mapping[str, Any]) -> tuple[str, str]:
    portfolio = settings.get("portfolio") if isinstance(settings.get("portfolio"), dict) else {}
    amount = portfolio.get("initial_capital")
    capital = ""
    try:
        if amount not in (None, ""):
            number = float(amount)
            capital = str(int(number)) if number == int(number) else str(number)
    except (TypeError, ValueError):
        capital = ""
    allocation = portfolio.get("allocation") if isinstance(portfolio.get("allocation"), dict) else {}
    mode = _ALLOC.get(str(allocation.get("mode") or "").strip(), "")
    return capital, mode


def _replace_block(text: str, slot_line: str, lines: List[str]) -> str:
    if not lines:
        return text
    rows = text.splitlines()
    start = next((i for i, line in enumerate(rows) if line.strip() == slot_line), None)
    if start is None:
        return text
    end = start
    while end < len(rows) and rows[end].strip() == slot_line:
        end += 1
    return "\n".join([*rows[:start], *lines, *rows[end:]])


def _replace_line(text: str, old: str, new: str) -> str:
    if not new:
        return text
    return text.replace(old, new, 1)
