"""策略目录是否存在，以及扫描该用哪一条。选种类交给模型。"""

from __future__ import annotations

import json
import re
from typing import Any, Mapping, Optional, Tuple

from core.modules.agent.core.tools.strategy._strategy_key import (
    strategy_dir_exists,
    strategy_folder,
)


def strategy_key_from_task(task: Optional[Mapping[str, Any]]) -> str:
    if not isinstance(task, Mapping):
        return ""
    binding = task.get("binding")
    if not isinstance(binding, Mapping):
        return ""
    return str(binding.get("strategy_key") or "").strip().strip("/")


# 文件已写过或作业已跑过：下一句是接着这条策略，不是新开一条
_EXECUTED_STAGES = frozenset({"written", "validated", "running", "reported"})
# 可以改规则并重跑的进度。running 先等作业结束，不在半路改文件。
REVISE_STAGES = frozenset({"written", "validated", "reported"})


def bound_strategy_key(session_id: str) -> str:
    """当前任务或最近一张任务卡上的策略 key。"""
    from core.modules.agent.core.infra.memory.task_memory import (
        get_recent_cards,
        get_task,
    )

    key = strategy_key_from_task(get_task(session_id))
    if key:
        return key
    for card in reversed(get_recent_cards(session_id)):
        key = strategy_key_from_task(card)
        if key:
            return key
    return ""


def executed_strategy(session_id: str) -> Tuple[str, str]:
    """管线已写过或跑过时返回 ``(key, stage)``；否则 ``("", "")``。看 stage，不看用户原话。"""
    from core.modules.agent.core.infra.memory.task_memory import (
        get_recent_cards,
        get_task,
    )

    task = get_task(session_id)
    stage = str((task or {}).get("stage") or "").strip()
    if stage in _EXECUTED_STAGES:
        key = strategy_key_from_task(task)
        if key:
            return key, stage
    for card in reversed(get_recent_cards(session_id)):
        stage = str(card.get("stage") or "").strip()
        if stage not in _EXECUTED_STAGES:
            continue
        key = strategy_key_from_task(card)
        if key:
            return key, stage
    return "", ""


def executed_strategy_key(session_id: str) -> str:
    """管线已写过或跑过时返回策略 key；否则空。"""
    return executed_strategy(session_id)[0]


def resolve_strategy_presence(
    key: str = "",
    *,
    task: Optional[Mapping[str, Any]] = None,
) -> Tuple[str, bool]:
    """返回 ``(key, exists)``。无 key 时 ``exists=False``。"""
    raw = str(key or "").strip().strip("/") or strategy_key_from_task(task)
    if not raw:
        return "", False
    return raw, strategy_dir_exists(raw)


def resolve_scan_strategy_keys(
    *,
    explicit: str = "",
    session_id: str = "",
    user_text: str = "",
) -> list[str]:
    """这次要扫的策略。只认上下文、记忆，或用户点名的已有 key。不知道就返回空，交给用户从全表里选。"""
    named = named_strategy_keys(user_text)
    if named:
        return named
    raw = str(explicit or "").strip().strip("/")
    if raw:
        parts = [part.strip().strip("/") for part in re.split(r"[,，、\s]+", raw) if part.strip()]
        return parts or [raw]
    bound = bound_strategy_key(session_id) if str(session_id or "").strip() else ""
    parts = [part.strip().strip("/") for part in re.split(r"[,，、\s]+", bound) if part.strip()]
    existing = [part for part in parts if strategy_dir_exists(part)]
    return existing


def named_strategy_keys(text: str) -> list[str]:
    """这句话里出现的已有策略 key（可多个）。只认标识，不解释想扫哪一类。"""
    raw = str(text or "").strip().strip("`").strip()
    catalog = _strategy_catalog()
    keys = [key for key, _name in catalog]
    if not raw or not keys:
        return []
    lowered = raw.lower()
    for key in keys:
        if lowered == key.lower():
            return [key]
    found: list[str] = []
    remaining = raw
    for key in sorted(keys, key=len, reverse=True):
        pattern = re.compile(rf"(?<![\w/]){re.escape(key)}(?![\w/])", re.I)
        if pattern.search(remaining):
            found.append(key)
            remaining = pattern.sub(" ", remaining)
    return found


def scan_choice() -> tuple[bool, str]:
    """这次默认用的档，以及该档为什么不能开扫。

    返回 ``(demo, reason)``。reason 非空时不要开扫，也不要改去更新数据。
    身份只影响默认档；拿不到档位时按演示。
    """
    try:
        from core.modules.strategy import Strategy

        demo = bool(Strategy.scan_default_demo())
    except Exception:
        return True, "无法判断扫描数据是否可用。"
    return demo, explain_scan_block(demo)


def _strict_refusal_next(*, demo: bool) -> str:
    """严格被拒时的下一步。demo 档不追加。"""
    if demo:
        return ""
    try:
        from core.modules.strategy import Strategy

        not_pro = bool(Strategy.scan_default_demo())
    except Exception:
        not_pro = True
    if not_pro:
        return (
            "官方更新不会接受这次请求。可以改用演示模式，"
            "或用自己的数据源把行情补到真实交易日。"
        )
    return "要现在更新数据吗？同意后再更新，不要擅自开始。"


def explain_scan_block(demo: bool) -> str:
    """拒绝原因。严格被拒时附上下一步，演示被拒时只说原因。"""
    reason = scan_refusal(demo)
    if not reason or demo:
        return reason
    nxt = _strict_refusal_next(demo=False)
    return f"{reason}\n{nxt}" if nxt else reason


def scan_refusal(demo: bool) -> str:
    """选定档位后的拒绝原因。空串表示可以开扫。"""
    try:
        from core.modules.strategy import Strategy

        return str(Strategy.scan_block_reason(demo=bool(demo)) or "").strip()
    except Exception:
        return "无法判断扫描数据是否可用。"


def scan_anchor_date(*, demo: bool) -> str:
    """演示模式用非严格锚点日；严格模式用数据截止日。失败则空串。"""
    try:
        from core.modules.strategy import Strategy

        ctx = Strategy.scan_page_context()
    except Exception:
        return ""
    if not isinstance(ctx, dict):
        return ""
    if demo:
        return str(ctx.get("demo_scan_cutoff_date") or "").strip()
    data_end = ctx.get("data_end") if isinstance(ctx.get("data_end"), dict) else {}
    return str(
        data_end.get("effective_end_date")
        or data_end.get("assumed_latest_completed_trading_date")
        or ""
    ).strip()


def all_strategy_choice_labels() -> list[str]:
    """本机全部策略，供用户选择。"""
    return strategy_choice_labels([key for key, _name in _strategy_catalog()])


def strategy_choice_labels(keys: list[str]) -> list[str]:
    """``key（显示名）``。"""
    labels = {key.lower(): name for key, name in _strategy_catalog()}
    out: list[str] = []
    for key in keys:
        raw = str(key or "").strip().strip("/")
        if not raw:
            continue
        name = labels.get(raw.lower(), "")
        out.append(f"{raw}（{name}）" if name and name != raw else raw)
    return out


def _strategy_catalog() -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    seen: set[str] = set()
    for info in _strategy_infos():
        key = str(info.get("key") or info.get("unique_relative_path") or "").strip().strip("/")
        if not key or key.lower() in seen:
            continue
        seen.add(key.lower())
        name = str(info.get("display_name") or "").strip()
        rows.append((key, name))
    return rows


def _strategy_infos() -> list[dict]:
    try:
        from core.modules.strategy import Strategy

        rows = Strategy.list_strategy_infos()
    except Exception:
        return []
    return [row for row in rows if isinstance(row, dict)]


def latest_simulation_version(key: str) -> str:
    """若本地已有 simulation 产物，返回最新 version_id（字符串）；否则空。"""
    raw = str(key or "").strip().strip("/")
    if not raw:
        return ""
    located = strategy_folder(raw)
    if isinstance(located, dict):
        return ""
    folder, _rel = located
    meta_path = folder / "results" / "simulations" / "meta.json"
    if not meta_path.is_file():
        return ""
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return ""
    if not isinstance(meta, dict):
        return ""
    registry = meta.get("registry")
    if isinstance(registry, dict) and registry:
        # 取数字最大的版本号
        best = ""
        best_n = -1
        for vid, row in registry.items():
            try:
                n = int(str(vid))
            except (TypeError, ValueError):
                continue
            if n < best_n:
                continue
            steps = (row or {}).get("steps") if isinstance(row, dict) else None
            if isinstance(steps, dict) and not any(
                str(v).lower() == "ok" for v in steps.values()
            ):
                continue
            best_n = n
            best = str(vid)
        if best:
            return best
    # meta 无 registry 时扫子目录
    sims = folder / "results" / "simulations"
    if not sims.is_dir():
        return ""
    nums = []
    for child in sims.iterdir():
        if child.is_dir() and child.name.isdigit():
            nums.append(int(child.name))
    return str(max(nums)) if nums else ""


# task.stage → 下一步指引（与本地盘上事实互补：stage 是任务进度，存在性看上面两条）
_STAGE_HINTS: dict[str, str] = {
    "planned": "计划已确认：按 create（若缺目录）→ write/patch → validate → start 推进。",
    "created": "目录已建：下一步 strategy_ops action=write（或 patch），写齐 strategy.py 与 settings。",
    "written": "文件已写：下一步 strategy_ops action=validate；validate 过了才准 start。",
    "validated": "validate 已过：下一步 start_strategy_job（ignore_cache:true），禁止再 ops 空转。",
    "running": "作业已启动：下一步 read_report（kind=execution）；禁止直接 reply 空转。",
    "reported": "报告已经交给过用户。不要再 read_report 复述。按用户这句 write/patch → validate → start 重跑。",
}


def strategy_presence_nudge(
    key: str,
    *,
    exists: bool,
    result_version: str = "",
    stage: str = "",
) -> str:
    """写入 worker 上下文的本地事实卡。"""
    k = str(key or "").strip().strip("/")
    if not k:
        return ""
    bits = []
    if exists:
        bits.append(
            f"【本地状态】策略 `{k}` 目录已存在。"
            "禁止 strategy_ops action=create；"
            "只能 write / patch → validate → start_strategy_job（开干须 ignore_cache:true）。"
        )
    else:
        bits.append(
            f"【本地状态】策略 `{k}` 目录尚不存在。"
            "须先 strategy_ops action=create，再 write → validate → start_strategy_job。"
        )
    ver = str(result_version or "").strip()
    st = str(stage or "").strip()
    if ver and st == "reported":
        bits.append(
            f"【本地结果】版本 `{ver}` 的报告已经交付。"
            "禁止 read_report 再讲一遍。按用户这句改策略并重跑。"
        )
    elif ver and st in {"written", "validated"}:
        bits.append(
            f"【本地结果】盘上有旧版本 `{ver}`。"
            "先完成当前 write/validate/start，不要先读旧报告复述。"
        )
    elif ver:
        bits.append(
            f"【本地结果】已有 simulation 版本 `{ver}`（enum/price 已落盘）。"
            "禁止空转；立刻 `read_report`（kind=execution，layers:[\"enum\",\"price\"]，"
            f"version_id={ver}）读出机会数/收益后再 reply。"
            "机会数为 0 也要先读报告说明，不要假装没跑完。"
        )
    hint = _STAGE_HINTS.get(st, "")
    if hint:
        bits.append(f"【任务进度】stage={st}：{hint}")
    return "\n".join(bits)
