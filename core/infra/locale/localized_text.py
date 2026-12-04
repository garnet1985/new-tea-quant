"""Userspace 配置内联多语文案：``loc(zh_hans=..., en=..., default=...)``。

与 ``Locale.t(key)`` 不同：文案写在参数里，不查模块 message 表。
供策略 / 标签 / data_contract 等任意 ``settings.py`` 共用（SSOT 在 ``infra.locale``）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional, Tuple

from core.infra.locale.constants import FALLBACK_LANG, canonicalize_lang


@dataclass(frozen=True)
class LocalizedText:
    """可 round-trip 的多语文案标记（``pprint`` / ``repr`` 还原为 ``loc(...)``）。"""

    texts: Tuple[Tuple[str, str], ...]
    default: str

    def as_map(self) -> Dict[str, str]:
        return {lang: text for lang, text in self.texts}

    def resolve(self, lang: Optional[str] = None) -> str:
        texts = self.as_map()
        if not texts:
            return ""
        current = canonicalize_lang(lang) if lang is not None else ""
        if not current:
            try:
                from core.infra.locale.locale import Locale

                current = canonicalize_lang(Locale.get_lang())
            except Exception:
                current = canonicalize_lang(self.default) or FALLBACK_LANG
        for candidate in (
            current,
            canonicalize_lang(self.default),
            FALLBACK_LANG,
            next(iter(texts)),
        ):
            if candidate and candidate in texts:
                return texts[candidate]
        return next(iter(texts.values()))

    def __str__(self) -> str:
        return self.resolve()

    def __repr__(self) -> str:
        parts = [f"{lang}={text!r}" for lang, text in self.texts]
        if self.default:
            parts.append(f"default={self.default!r}")
        return f"loc({', '.join(parts)})"


def loc(**kwargs: Any) -> LocalizedText:
    """``loc(zh_hans='…', en='…', default='zh_hans')`` — 参数名一律小写语言码。"""
    raw_default = kwargs.pop("default", None)
    texts: Dict[str, str] = {}
    for key, value in kwargs.items():
        code = canonicalize_lang(key)
        if not code:
            raise ValueError("loc() language code required")
        text = str(value if value is not None else "")
        if code in texts:
            raise ValueError(f"loc() duplicate language: {code}")
        texts[code] = text
    if not texts:
        raise ValueError("loc() requires at least one language text")
    if raw_default is None:
        default = (
            "zh_hans"
            if "zh_hans" in texts
            else (FALLBACK_LANG if FALLBACK_LANG in texts else next(iter(texts)))
        )
    else:
        default = canonicalize_lang(raw_default)
        if default not in texts:
            raise ValueError(
                f"loc() default={default!r} missing from languages {sorted(texts)}"
            )
    ordered = tuple(sorted(texts.items(), key=lambda item: item[0]))
    return LocalizedText(texts=ordered, default=default)


def resolve_localized(value: Any, *, lang: Optional[str] = None) -> Any:
    """递归把 ``LocalizedText`` 收成当前语言字符串；其它结构原样。"""
    if isinstance(value, LocalizedText):
        return value.resolve(lang)
    if isinstance(value, list):
        return [resolve_localized(item, lang=lang) for item in value]
    if isinstance(value, tuple):
        return tuple(resolve_localized(item, lang=lang) for item in value)
    if isinstance(value, dict):
        return {
            key: resolve_localized(item, lang=lang) for key, item in value.items()
        }
    return value


def tree_has_localized(value: Any) -> bool:
    if isinstance(value, LocalizedText):
        return True
    if isinstance(value, (list, tuple)):
        return any(tree_has_localized(item) for item in value)
    if isinstance(value, dict):
        return any(tree_has_localized(item) for item in value.values())
    return False


def localized_text_ns() -> Mapping[str, Any]:
    """供 ``settings.py`` exec 注入。"""
    return {"loc": loc, "LocalizedText": LocalizedText}


__all__ = [
    "LocalizedText",
    "loc",
    "resolve_localized",
    "tree_has_localized",
    "localized_text_ns",
]
