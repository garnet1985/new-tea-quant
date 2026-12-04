"""BFF platform egress strings via ``Locale.t`` (v1: manual ``{name}`` replace)."""

from __future__ import annotations


def t(key: str, **vars: object) -> str:
    from core.infra.locale import Locale

    text = Locale.t(key)
    for name, value in vars.items():
        text = text.replace("{" + name + "}", str(value))
    return text
