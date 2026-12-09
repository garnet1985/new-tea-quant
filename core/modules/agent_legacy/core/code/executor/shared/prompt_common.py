"""Shared helpers for building prompts (no long Chinese copy here)."""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import (
    load_prompt,
    load_section,
)
from core.modules.agent_legacy.core.code.policy_bind import active_policy_sections


def product_identity_text(*, include_can_do: bool = True) -> str:
    """红线 + 职责边界（注入 explain/worker/chat system；不含越界固定回复全文）。

    产品态（会员）优先用 ntq_external 下发的 sections；框架态读本地 md。
    ``include_can_do=False`` 给 worker/chat：少塞能力清单，避免模型照抄成用户回复。
    """
    remote = active_policy_sections()
    if remote:
        redlines = str(remote.get("redlines") or "").rstrip()
        can_do = str(remote.get("responsibility_can_do") or "").strip()
        cannot_do = str(remote.get("responsibility_cannot_do") or "").strip()
        if not can_do:
            can_do = load_section("global/responsibility.md", "can_do")
        if not cannot_do:
            cannot_do = load_section("global/responsibility.md", "cannot_do")
    else:
        redlines = load_prompt("global/redlines.md").rstrip()
        can_do = load_section("global/responsibility.md", "can_do")
        cannot_do = load_section("global/responsibility.md", "cannot_do")
    try:
        ext = load_section("global/responsibility.md", "userspace_extensions")
    except KeyError:
        ext = ""
    parts = [redlines]
    if include_can_do and can_do.strip():
        parts.append(f"## 职责·能做\n{can_do}")
    if cannot_do.strip():
        parts.append(f"## 职责·不做\n{cannot_do}")
    body = "\n\n".join(p for p in parts if p and str(p).strip())
    if ext.strip():
        body += f"\n\n## 用户扩展免责\n{ext.strip()}"
    disc = ""
    if remote and isinstance(remote.get("disclaimers"), dict):
        disc = str(remote["disclaimers"].get("specific") or "").strip()
    if disc:
        body += f"\n\n## 特定免责（产品准则）\n{disc}"
    body += (
        "\n\n## 对用户说话时\n"
        "以上是约束，**禁止**把「职责·能做 / 红线全文 / 身份说明书」照抄或改写成给用户的 reply；"
        "卡住时只说本轮具体障碍和下一步，不要背能力清单。"
    )
    return body.rstrip()


def param_text(schema: Dict[str, Any]) -> str:
    props = schema.get("properties") if isinstance(schema, dict) else None
    if not isinstance(props, dict) or not props:
        return "无"
    required = set(schema.get("required") or [])
    bits = []
    for name, meta in props.items():
        desc = ""
        if isinstance(meta, dict):
            desc = str(meta.get("description") or "").strip()
        mark = "" if name in required else "，可省略"
        bits.append(f"{name}（{desc}{mark}）" if desc else f"{name}{mark}")
    return "；".join(bits)
