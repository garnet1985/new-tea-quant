"""Locale（``infra.locale``）— 模块文案、当前语言、userspace 内联多语。

公开门面::

    from core.infra.locale import Locale, loc

    Locale.t("some.key")
    Locale.set_lang("zh_hans")
    title = loc(zh_hans="标题", en="Title", default="zh_hans")
"""

from .locale import Locale
from .localized_text import (
    LocalizedText,
    loc,
    localized_text_ns,
    resolve_localized,
    tree_has_localized,
)

__all__ = [
    "Locale",
    "LocalizedText",
    "loc",
    "localized_text_ns",
    "resolve_localized",
    "tree_has_localized",
]
