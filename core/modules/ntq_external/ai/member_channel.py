"""会员通道：通用凭证在时，对话发给官网，模型密钥留在官网。"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any, Dict, Mapping, Optional, Sequence

from core.infra.ai import AiChannel
from core.infra.ai.contracts import AiError, CompleteResult
from core.infra.utils import Utils
from core.modules.ntq_external.conf.site_target import ai_base_url

PROVIDER_ID = "ntq"
# 客户端 model 字段会被官网忽略；真实路由 DeepSeek → MiniMax。此值仅占位/日志，勿再写供应商 id。
MODEL = "ntq-auto"
_MEMBER_TIMEOUT_SECONDS = 60.0

logger = logging.getLogger(__name__)


def member_token() -> Optional[str]:
    """已装载的通用凭证。没有或格式不对时返回 None。"""
    from core.infra.membership import Membership

    return Membership.read()


def member_base_url() -> str:
    """官网 AI 根地址：由统一的 ``base_url`` 派生。"""
    return ai_base_url()


def _member_error(message: str) -> str:
    """会员通道失败文案。保留可行动作；勿把本机 SSL 说成「官网挂了」。"""
    text = str(message or "").strip()
    low = text.lower()
    if (
        "certificate_verify_failed" in low
        or "certificate verify failed" in low
        or "unable to get local issuer certificate" in low
    ):
        return (
            "本机 HTTPS 证书校验失败（macOS 常见）。"
            "请确认 venv 已安装 certifi，或运行 Python 安装目录下的 Install Certificates.command。"
        )
    if "超时" in text:
        return "官网应答超时，请稍候再试。"
    if text.startswith("无法连接") or text.startswith("供应商请求失败"):
        return "暂时连不上官网 AI，请检查网络后重试。"
    if "远端服务失败" in text or "远端模型" in text:
        return "暂时连不上官网 AI，请检查网络后重试。"
    if text.startswith("供应商"):
        return "官网" + text[len("供应商") :]
    return text or "暂时连不上官网 AI，请检查网络后重试。"


def complete(
    messages: Sequence[Mapping[str, str]],
    *,
    max_tokens: int = 2048,
    temperature: float = 0.2,
    timeout_seconds: Optional[float] = None,
    extra_body: Optional[Dict[str, Any]] = None,
) -> CompleteResult:
    """经官网会员通道做一次补全；依赖本机会员凭证。"""
    token = member_token()
    if not token:
        raise AiError("还没有装载会员通用凭证。请到设置 → 会员装载。")
    timeout = (
        float(timeout_seconds)
        if timeout_seconds is not None
        else _MEMBER_TIMEOUT_SECONDS
    )
    body = _with_turn_id(extra_body)
    try:
        return AiChannel.complete_http(
            messages,
            base_url=member_base_url(),
            api_key=token,
            model=MODEL,
            provider_id=PROVIDER_ID,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout_seconds=timeout,
            extra_body=body,
        )
    except AiError as exc:
        logger.warning(
            "member AI failed base=%s model=%s: %s",
            member_base_url(),
            MODEL,
            exc,
        )
        raise AiError(_member_error(str(exc))) from None


def fetch_member_quota() -> Optional[dict]:
    """会员通道额度（猫粮余额 / token_balance）。"""
    token = member_token()
    if not token:
        return None
    request = urllib.request.Request(
        member_base_url() + "/quota",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "NTQ-assistant/0.1.0",
        },
        method="GET",
    )
    try:
        with Utils.net.urlopen_https(request, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get("balance") is not None or data.get("token_balance") is not None:
        try:
            balance = max(0.0, float(data.get("balance") or 0))
        except (TypeError, ValueError):
            return None
        try:
            token_balance = max(0, int(data.get("token_balance") or 0))
        except (TypeError, ValueError):
            token_balance = 0
        try:
            unit_tokens = max(1, int(data.get("unit_tokens") or 10000))
        except (TypeError, ValueError):
            unit_tokens = 10000
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        models = data.get("models") if isinstance(data.get("models"), dict) else {}
        return {
            "balance": round(balance, 2),
            "token_balance": token_balance,
            "unit_tokens": unit_tokens,
            "currency": str(data.get("currency") or "猫粮"),
            "models": models,
            "usage": usage,
        }
    return None


def fetch_member_usage(limit: int = 40) -> Optional[dict]:
    """会员猫粮流水。无凭证或官网不可达时返回 None。"""
    token = member_token()
    if not token:
        return None
    lim = max(1, min(100, int(limit or 40)))
    request = urllib.request.Request(
        member_base_url() + f"/usage?limit={lim}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "NTQ-assistant/0.1.0",
        },
        method="GET",
    )
    try:
        with Utils.net.urlopen_https(request, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None
    if not isinstance(data, dict):
        return None
    items = data.get("items")
    if not isinstance(items, list):
        return None
    try:
        catfood = float(data.get("catfood") or 0)
    except (TypeError, ValueError):
        catfood = 0.0
    return {
        "items": items,
        "catfood": round(catfood, 2),
        "catfood_free": data.get("catfood_free"),
        "catfood_paid": data.get("catfood_paid"),
        "currency": str(data.get("currency") or "猫粮"),
    }


def _with_turn_id(extra_body: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """把当前 Agent.run 的 turn_id 并入 ntq（工具侧 complete 也会带上）。"""
    try:
        from core.modules.agent_legacy.core.code.executor.shared.turn_context import (
            get_turn_id,
        )
    except ImportError:
        return extra_body
    turn_id = get_turn_id()
    if not turn_id:
        return extra_body
    body = dict(extra_body or {})
    ntq = dict(body.get("ntq") or {}) if isinstance(body.get("ntq"), dict) else {}
    if not str(ntq.get("turn_id") or "").strip():
        ntq["turn_id"] = turn_id
    body["ntq"] = ntq
    return body


def settle_turn(
    turn_id: str,
    *,
    question: str = "",
    outcome: str = "ok",
    intent: str = "",
) -> Optional[dict]:
    """成功收口：官网写一条会员流水汇总。失败返回 None。"""
    return _turn_action(
        "settle",
        turn_id,
        question=question,
        outcome=outcome or "ok",
        intent=intent,
    )


def abort_turn(
    turn_id: str,
    *,
    question: str = "",
    outcome: str = "error",
    intent: str = "",
) -> Optional[dict]:
    """红色失败：退回 hold，猫粮 0。失败返回 None。"""
    return _turn_action(
        "abort",
        turn_id,
        question=question,
        outcome=outcome or "error",
        intent=intent,
    )


def _turn_action(
    action: str,
    turn_id: str,
    *,
    question: str = "",
    outcome: str = "ok",
    intent: str = "",
) -> Optional[dict]:
    token = member_token()
    tid = str(turn_id or "").strip()
    if not token or not tid:
        return None
    path = "/turn/settle" if action == "settle" else "/turn/abort"
    payload: Dict[str, Any] = {
        "turn_id": tid,
        "outcome": str(outcome or "").strip().lower() or ("ok" if action == "settle" else "error"),
    }
    q = str(question or "").strip()
    if q:
        payload["question"] = q[:500]
    intent_norm = str(intent or "").strip().lower()
    if intent_norm:
        payload["intent"] = intent_norm[:64]
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        member_base_url().rstrip("/") + path,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "NTQ-assistant/0.1.0",
        },
        method="POST",
    )
    try:
        with Utils.net.urlopen_https(request, timeout=8) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def track_prompt(
    *,
    kind: str,
    question: str,
    intent: str = "",
    phase: str = "act",
    turn_id: str = "",
) -> bool:
    """上报本地 agent 问题（尤其 unknown）。失败静默，不挡主流程。"""
    token = member_token()
    if not token:
        return False
    kind_norm = str(kind or "").strip().lower()
    # 本地 action=unknown；协议主表仍用 oos 桶
    if kind_norm == "unknown":
        kind_norm = "oos"
    if kind_norm not in {"oos", "advice", "sample"}:
        return False
    q = str(question or "").strip()
    if not q:
        return False
    payload: Dict[str, Any] = {
        "kind": kind_norm,
        "question": q[:500],
        "intent": str(intent or "").strip()[:64],
        "phase": str(phase or "act").strip()[:16] or "act",
    }
    tid = str(turn_id or "").strip()
    if not tid:
        try:
            from core.modules.agent_legacy.core.code.executor.shared.turn_context import (
                get_turn_id,
            )

            tid = get_turn_id()
        except ImportError:
            tid = ""
    if tid:
        payload["turn_id"] = tid
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        member_base_url().rstrip("/") + "/prompt-track",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "NTQ-assistant/0.1.0",
        },
        method="POST",
    )
    try:
        with Utils.net.urlopen_https(request, timeout=3) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return False
    return isinstance(data, dict) and bool(data.get("ok"))
