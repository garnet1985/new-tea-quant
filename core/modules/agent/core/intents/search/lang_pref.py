"""外网命中语言偏好：跟 UI / 用户问句对齐，丢掉明显异语噪声。"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Sequence

# 明显异于简中 UI 的文字系统（阿拉伯 / 希伯来 / 泰文 / 西里尔 …）
_FOREIGN_SCRIPT_RE = re.compile(
    r"["
    r"\u0600-\u06FF"  # Arabic
    r"\u0750-\u077F"
    r"\u0590-\u05FF"  # Hebrew
    r"\u0E00-\u0E7F"  # Thai
    r"\u0400-\u04FF"  # Cyrillic
    r"\u3040-\u30FF"  # Hiragana/Katakana（问句非日文时当噪声）
    r"]"
)

_AR_HOST_RE = re.compile(
    r"(^|://)(ar|fa|he|ru|th|ja|ko)\.|/(ar|fa|he|ru|th|ja|ko)(/|$)",
    re.I,
)

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def resolve_reply_lang(*, user_text: str = "", preferred: str = "") -> str:
    """回答语言：显式 preferred > Global/UI > 问句脚本 > zh_hans。"""
    pref = str(preferred or "").strip().lower().replace("-", "_")
    if pref:
        return pref
    try:
        from core.modules.agent.core.infra.memory.global_memory import get_global_memory

        g_lang = str((get_global_memory() or {}).get("language") or "").strip()
        if g_lang:
            return g_lang.lower().replace("-", "_")
    except Exception:
        pass
    try:
        from core.infra.locale import Locale

        ui = str(Locale.get_lang() or "").strip().lower().replace("-", "_")
        if ui:
            return ui
    except Exception:
        pass
    raw = str(user_text or "")
    if _CJK_RE.search(raw):
        return "zh_hans"
    return "zh_hans"


def prefers_cjk(lang: str) -> bool:
    key = str(lang or "").lower().replace("-", "_")
    return key.startswith("zh") or key in {"zh", "zh_hans", "zh_hant", "zh_cn", "zh_tw"}


def hit_matches_lang(hit: Mapping[str, Any], *, lang: str) -> bool:
    """命中是否与目标语言相容；异语脚本 / ar. 子域直接否。"""
    if not isinstance(hit, Mapping):
        return False
    title = str(hit.get("title") or "")
    snippet = str(hit.get("snippet") or hit.get("text") or hit.get("summary") or "")
    url = str(hit.get("url") or hit.get("link") or "")
    blob = f"{title}\n{snippet}\n{url}"
    if prefers_cjk(lang):
        if _FOREIGN_SCRIPT_RE.search(blob):
            return False
        if _AR_HOST_RE.search(url):
            return False
        # 无任何汉字且标题很长 → 多半是纯外文页，降权为不匹配
        if title and not _CJK_RE.search(title) and not _CJK_RE.search(snippet):
            if len(title) >= 24:
                return False
        return True
    # 非中文目标：至少不要塞进阿拉伯文（除非目标就是 ar）
    if not str(lang).lower().startswith("ar") and _FOREIGN_SCRIPT_RE.search(blob):
        # 仅挡阿拉伯/希伯来等；拉丁文保留
        if re.search(r"[\u0600-\u06FF\u0590-\u05FF]", blob):
            return False
    return True


def filter_hits_for_lang(
    hits: Sequence[Mapping[str, Any]],
    *,
    lang: str,
    limit: int = 5,
) -> List[Dict[str, Any]]:
    """先收相容命中；若全被滤掉则退回原文前几条（避免空结果）。"""
    rows = [dict(h) for h in hits if isinstance(h, Mapping)]
    if not rows:
        return []
    kept = [h for h in rows if hit_matches_lang(h, lang=lang)]
    if kept:
        return kept[: max(1, int(limit))]
    return rows[: max(1, int(limit))]
