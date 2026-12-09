"""get_spot_quote 降级链（无真实外网）。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

from core.modules.agent_legacy.core.code.tools.data import spot_quote as mod


def test_get_spot_quote_requires_symbol() -> None:
    out = mod.get_spot_quote({})
    assert out["ok"] is False
    assert "symbol" in out["error"]


def test_get_spot_quote_akshare_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_ak(symbol: str, attempts: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        attempts.append({"source": "akshare", "ok": True})
        return {
            "symbol": "600036",
            "price": 35.5,
            "change_pct": 1.2,
            "source": "akshare/eastmoney_bid_ask",
            "delay_note": "delayed",
        }

    monkeypatch.setattr(mod, "_via_akshare_spot", fake_ak)
    monkeypatch.setattr(mod, "_via_tushare", lambda *_a, **_k: None)
    monkeypatch.setattr(mod, "_via_akshare_last_daily", lambda *_a, **_k: None)
    out = mod.get_spot_quote({"symbol": "600036"})
    assert out["ok"] is True
    assert out["price"] == 35.5
    assert out["attempts"][0]["ok"] is True
    assert "disclaimer" in out
    assert "as_of" in out


def test_get_spot_quote_falls_through(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(
        symbol: str, attempts: List[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        attempts.append({"source": "x", "ok": False, "error": "down"})
        return None

    monkeypatch.setattr(mod, "_via_akshare_spot", fail)
    monkeypatch.setattr(mod, "_via_tushare", fail)
    monkeypatch.setattr(mod, "_via_akshare_last_daily", fail)
    out = mod.get_spot_quote({"symbol": "600036"})
    assert out["ok"] is False
    assert len(out["attempts"]) >= 1
    assert "next_hint" in out
