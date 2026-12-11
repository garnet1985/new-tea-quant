"""已执行策略的改条件：一次决策，然后程序 patch → validate → start。

不进 worker 的自由工具环，模型拿不到 read_file / list_dir / search_files。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.modules.agent.core.infra.llm.complete import ask
from core.modules.agent.core.infra.llm.decision import json_object
from core.modules.agent.core.infra.llm.prompt_loader import load_section
from core.modules.agent.core.policy.conf import PRODUCT_PROVIDER_ID, WORKER_MAX_TOKENS

_PROMPT = "intents/work/prompts/revise.md"
_RULES_MAX = 12_000
_HOWTO_MAX = 3_000
_FILE_NAMES = ("strategy.py", "settings.py")
_RUNNING = frozenset({"running", "pending", "queued", ""})


def load_strategy_rules(key: str) -> str:
    """程序读出这条策略的钩子和 settings。模型不再自己找文件。"""
    from core.modules.agent.core.tools.strategy._strategy_key import strategy_folder

    located = strategy_folder(str(key or "").strip())
    if isinstance(located, dict):
        return ""
    folder, _rel = located
    parts: List[str] = []
    for name in _FILE_NAMES:
        path = folder / name
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if len(text) > _RULES_MAX:
            text = text[:_RULES_MAX] + "\n# …已截断\n"
        parts.append(f"## {name}\n{text}")
    return "\n\n".join(parts)


def parse_revise_decision(raw: str) -> Dict[str, Any]:
    """决策 JSON → patch / strategy_py / ask。有改动时忽略同时给出的 ask。"""
    payload = json_object(raw)
    if not isinstance(payload, dict):
        return {}
    out: Dict[str, Any] = {}
    patch = payload.get("patch")
    if isinstance(patch, dict) and patch:
        cleaned = {
            str(k): v
            for k, v in patch.items()
            if str(k) != "is_enabled" and v not in ({}, [], "", None)
        }
        if cleaned:
            out["patch"] = cleaned
    strategy_py = payload.get("strategy_py")
    if isinstance(strategy_py, str) and strategy_py.strip():
        out["strategy_py"] = strategy_py.strip()
    if out:
        return out
    ask_text = str(payload.get("ask") or "").strip()
    if ask_text:
        return {"ask": ask_text}
    return {}


def decide_revision(
    *,
    user_text: str,
    rules: str,
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
    error: str = "",
    howto: str = "",
) -> Dict[str, Any]:
    """一次决策点。无 provider 或模型失败 → 空，由调用方追问，不进工具环。"""
    pid = str(provider_id or "").strip()
    if not pid:
        return {}
    section = "retry" if str(error or "").strip() else "decide"
    system = load_section(_PROMPT, section)
    user = (
        f"用户原话：\n{user_text.strip()}\n\n"
        "已知事实：上一份报告已经交付。按这句改进场条件，不要复述旧报告。\n\n"
        f"当前规则：\n{rules}"
    )
    if str(error or "").strip():
        user += f"\n\n上次没有通过：\n{error.strip()}"
    if str(howto or "").strip():
        user += f"\n\n说明书：\n{howto.strip()}"
    try:
        raw = ask(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            provider_id=pid or PRODUCT_PROVIDER_ID,
            max_tokens=WORKER_MAX_TOKENS,
            billing=billing if isinstance(billing, dict) else None,
            trace_intent="work/revise",
        )
    except Exception:
        return {}
    return parse_revise_decision(raw)


def run_revise(
    *,
    session_id: str,
    key: str,
    user_text: str,
    provider_id: str,
    job: str = "",
    billing: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """patch（或写钩子）→ validate → start。validate/start 失败只再决策一次。"""
    rules = load_strategy_rules(key)
    if not rules:
        return {
            "reply": f"找不到策略 `{key}` 的规则文件，没法改条件。",
            "tools_seen": [],
        }
    job_name = str(job or "").strip() or _job_of(session_id)
    decision = decide_revision(
        user_text=user_text,
        rules=rules,
        provider_id=provider_id,
        billing=billing,
    )
    tools_seen: List[Dict[str, Any]] = []
    howto = ""
    for attempt in (1, 2):
        if decision.get("ask") and "patch" not in decision and "strategy_py" not in decision:
            return {"reply": str(decision["ask"]), "tools_seen": tools_seen}
        if "patch" not in decision and "strategy_py" not in decision:
            if attempt == 2:
                return {
                    "reply": "没能改出一版条件。请直接说要放宽或收紧的那一条。",
                    "tools_seen": tools_seen,
                }
            decision = decide_revision(
                user_text=user_text,
                rules=rules,
                provider_id=provider_id,
                billing=billing,
                error="没有给出 patch 或 strategy_py",
            )
            continue
        applied = _apply(session_id, key, decision)
        tools_seen.extend(applied["tools_seen"])
        if not applied["ok"]:
            if attempt == 2:
                return {"reply": _fail_reply(key, applied["error"]), "tools_seen": tools_seen}
            howto = howto or _howto()
            decision = decide_revision(
                user_text=user_text,
                rules=rules,
                provider_id=provider_id,
                billing=billing,
                error=applied["error"],
                howto=howto,
            )
            continue
        checked = _validate(session_id, key)
        tools_seen.extend(checked["tools_seen"])
        if not checked["ok"]:
            if attempt == 2:
                return {"reply": _fail_reply(key, checked["error"]), "tools_seen": tools_seen}
            howto = howto or _howto()
            decision = decide_revision(
                user_text=user_text,
                rules=load_strategy_rules(key) or rules,
                provider_id=provider_id,
                billing=billing,
                error=checked["error"],
                howto=howto,
            )
            continue
        started = _start(session_id, key, job_name)
        tools_seen.extend(started["tools_seen"])
        if not started["ok"]:
            if attempt == 2:
                return {"reply": _fail_reply(key, started["error"]), "tools_seen": tools_seen}
            howto = howto or _howto()
            decision = decide_revision(
                user_text=user_text,
                rules=load_strategy_rules(key) or rules,
                provider_id=provider_id,
                billing=billing,
                error=started["error"],
                howto=howto,
            )
            continue
        return {
            "reply": _started_reply(key, decision, started["status"]),
            "tools_seen": tools_seen,
        }
    return {
        "reply": "没能改出一版条件。请直接说要放宽或收紧的那一条。",
        "tools_seen": tools_seen,
    }


def _job_of(session_id: str) -> str:
    from core.modules.agent.core.infra.memory.task_memory import get_task

    task = get_task(session_id)
    binding = task.get("binding") if isinstance(task, dict) else None
    if isinstance(binding, dict):
        job = str(binding.get("job") or "").strip()
        if job:
            return job
    return "price_factor"


def _apply(session_id: str, key: str, decision: Dict[str, Any]) -> Dict[str, Any]:
    from core.modules.agent.core.tools.strategy.ops import strategy_ops

    seen: List[Dict[str, Any]] = []
    from core.modules.agent.core.turn_jobs import note_tool

    if decision.get("strategy_py"):
        note_tool("strategy_ops", {"action": "write", "key": key})
        result = strategy_ops(
            {
                "action": "write",
                "key": key,
                "strategy_py": decision["strategy_py"],
            }
        )
        seen.append(_seen("strategy_ops", result, action="write"))
        _remember(session_id, "strategy_ops", result)
        if not result.get("ok"):
            return {"ok": False, "error": _error_text(result), "tools_seen": seen}
    if decision.get("patch"):
        note_tool("strategy_ops", {"action": "patch", "key": key})
        result = strategy_ops({"action": "patch", "key": key, "patch": decision["patch"]})
        seen.append(_seen("strategy_ops", result, action="patch"))
        _remember(session_id, "strategy_ops", result)
        if not result.get("ok"):
            return {"ok": False, "error": _error_text(result), "tools_seen": seen}
    return {"ok": True, "error": "", "tools_seen": seen}


def _validate(session_id: str, key: str) -> Dict[str, Any]:
    from core.modules.agent.core.tools.strategy.ops import strategy_ops

    from core.modules.agent.core.turn_jobs import note_tool

    note_tool("strategy_ops", {"action": "validate", "key": key})
    result = strategy_ops({"action": "validate", "key": key})
    _remember(session_id, "strategy_ops", result)
    return {
        "ok": bool(result.get("ok")),
        "error": _error_text(result),
        "tools_seen": [_seen("strategy_ops", result, action="validate")],
    }


def _start(session_id: str, key: str, job: str) -> Dict[str, Any]:
    from core.modules.agent.core.tools.strategy.jobs import start_strategy_job

    from core.modules.agent.core.turn_jobs import note_tool

    payload = {"key": key, "job": job or "price_factor", "ignore_cache": True}
    note_tool("start_strategy_job", payload)
    result = start_strategy_job(payload)
    _remember(session_id, "start_strategy_job", result)
    status = str(result.get("status") or "").strip().lower()
    return {
        "ok": bool(result.get("ok")),
        "error": _error_text(result),
        "status": status,
        "tools_seen": [_seen("start_strategy_job", result)],
    }


def _remember(session_id: str, tool_name: str, result: Dict[str, Any]) -> None:
    if not result.get("ok"):
        return
    from core.modules.agent.core.infra.memory.session_store import (
        update_state_from_tool,
    )

    try:
        update_state_from_tool(result, session_id, tool_name=tool_name)
    except Exception:
        return


def _howto() -> str:
    from core.modules.agent.core.intents.work.doc_catalog import (
        card_by_id,
        load_card_body,
    )

    chunks: List[str] = []
    for doc_id in ("hooks", "settings"):
        card = card_by_id(doc_id)
        if card is None:
            continue
        body = load_card_body(card, max_chars=_HOWTO_MAX)
        if body:
            chunks.append(f"### {doc_id}\n{body}")
    return "\n\n".join(chunks)


def _seen(tool: str, result: Dict[str, Any], *, action: str = "") -> Dict[str, Any]:
    row: Dict[str, Any] = {
        "tool": tool,
        "ok": bool(result.get("ok")),
    }
    if action:
        row["action"] = action
    return row


def _error_text(result: Dict[str, Any]) -> str:
    err = result.get("error")
    if not err:
        err = result.get("errors")
    if isinstance(err, list):
        return "；".join(str(item) for item in err if str(item or "").strip())
    return str(err or "未通过").strip()


def _fail_reply(key: str, error: str) -> str:
    detail = str(error or "").strip() or "未通过"
    return f"策略 `{key}` 没能按这句改完：{detail}"


def _started_reply(key: str, decision: Dict[str, Any], status: str) -> str:
    bits = []
    patch = decision.get("patch")
    if isinstance(patch, dict) and patch:
        bits.append("设置 " + "、".join(sorted(str(k) for k in patch)))
    if decision.get("strategy_py"):
        bits.append("进场规则")
    what = "、".join(bits) or "条件"
    if status in _RUNNING:
        return (
            f"已改 `{key}` 的{what}，并重新开跑。"
            "作业还在后台跑，完成后回复「执行」看新结果。"
        )
    return f"已改 `{key}` 的{what}，并重跑完成。"
