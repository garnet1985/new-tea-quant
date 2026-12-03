"""Locale（``infra.locale``）— 模块文案与当前语言。

公开门面::

    from core.infra.locale import Locale

    Locale.t("some.key")
    Locale.get_lang()
    Locale.set_lang("zh-Hans")
"""

from .locale import Locale

__all__ = ["Locale"]
