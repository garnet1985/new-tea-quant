"""json_safe：LocalizedText 可进工具结果 JSON。"""

from __future__ import annotations

import json

from core.infra.locale import loc
from core.modules.agent_legacy.core.code.executor.shared.json_safe import dumps_json, jsonable


def test_dumps_localized_text() -> None:
    payload = {
        "ok": True,
        "meta": {"display_name": loc(zh_hans="低位财务底", en="x", default="zh_hans")},
    }
    try:
        json.dumps(payload)
        raised = False
    except TypeError:
        raised = True
    assert raised
    text = dumps_json(payload)
    loaded = json.loads(text)
    assert loaded["meta"]["display_name"] == "低位财务底"
    assert isinstance(jsonable(payload)["meta"]["display_name"], str)
