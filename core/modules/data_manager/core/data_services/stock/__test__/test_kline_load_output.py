#!/usr/bin/env python3
import unittest

from core.modules.data_manager import DataManager
from core.modules.data_manager.core.data_services.stock.sub_services.kline_service import (
    KlineService,
)

# 与演示安装包日期窗对齐（20230101–20251231）
# 标的须尽量落在当前分层抽样池；不在池内则 skip（全量库仍会跑）。
_DEMO_STOCK = "000333.SZ"
_DEMO_START = "20250102"
_DEMO_END = "20250110"
_EX_STOCK = "001227.SZ"
_EX_WINDOW_START = "20250120"
_EX_WINDOW_END = "20250128"
_EX_CHECK_DATE = "20250123"


class TestKlineLoadOutput(unittest.TestCase):
    def _require_rows(self, rows, *, stock: str, start: str, end: str):
        if not rows:
            self.skipTest(f"demo 库无 {stock} {start}–{end} 日线（抽样包可缺此标的）")
        return rows

    def _load_qfq_diverged_pair(self, dm: DataManager):
        """找一只在 _DEMO_START 上前复权价 ≠ 原始价的样本（依赖除权事件）。"""
        svc = dm.service.stock.kline
        adj = dm.get_table("sys_data_adj_factor_events")
        events = []
        if adj is not None:
            events = adj.load(
                "event_date > %s",
                (_DEMO_START,),
                order_by="event_date ASC",
            ) or []
        seen = []
        for ev in events:
            sid = str(ev.get("id") or "").strip()
            if not sid or sid in seen:
                continue
            seen.append(sid)
            raw = svc.load_raw(sid, "daily", _DEMO_START, _DEMO_START)
            qfq = svc.load_qfq_split(sid, "daily", _DEMO_START, _DEMO_START)
            if raw and qfq and raw[0].get("close") != qfq[0].get("close"):
                return raw, qfq
            if len(seen) >= 30:
                break
        self.skipTest(
            f"demo 包中 {_DEMO_START} 找不到前复权与原始收盘价不同的样本"
        )

    def test_load_qfq_uses_standard_ohlc_keys(self):
        dm = DataManager()
        rows = self._require_rows(
            dm.service.stock.kline.load_qfq_split(
                _DEMO_STOCK,
                term="daily",
                start_date=_DEMO_START,
                end_date=_DEMO_END,
            ),
            stock=_DEMO_STOCK,
            start=_DEMO_START,
            end=_DEMO_END,
        )
        row = rows[0]
        self.assertIn("open", row)
        self.assertIn("close", row)
        self.assertIn("high", row)
        self.assertIn("low", row)
        self.assertNotIn("qfq_open", row)
        self.assertNotIn("qfq_close", row)

    def test_load_qfq_embeds_raw_ohlc(self):
        dm = DataManager()
        raw_rows, qfq_rows = self._load_qfq_diverged_pair(dm)
        self.assertEqual(len(raw_rows), 1)
        self.assertEqual(len(qfq_rows), 1)
        qfq = qfq_rows[0]
        raw = raw_rows[0]
        self.assertIsInstance(qfq.get("raw"), dict)
        for field in ("open", "high", "low", "close"):
            self.assertEqual(qfq["raw"][field], raw[field])
        self.assertNotEqual(qfq["close"], qfq["raw"]["close"])
        self.assertIn("hfq", qfq)
        self.assertIn("adj_factor", qfq)
        self.assertAlmostEqual(
            qfq["hfq"]["close"],
            qfq["raw"]["close"] * float(qfq["adj_factor"]),
            places=6,
        )

    def test_load_raw_matches_db_ohlc(self):
        dm = DataManager()
        raw, qfq = self._load_qfq_diverged_pair(dm)
        self.assertEqual(len(raw), 1)
        self.assertEqual(len(qfq), 1)
        self.assertNotEqual(raw[0]["close"], qfq[0]["close"])

    def test_apply_qfq_snapshots_raw_even_without_event(self):
        kline = {"date": "20250102", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5}
        KlineService._apply_qfq_from_event_info(
            KlineService.__new__(KlineService),
            kline,
            {"event": None, "qfq_diff": 0.0, "is_adjusted": False},
            factor_latest=1.0,
        )
        self.assertEqual(
            kline["raw"],
            {"open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5},
        )
        self.assertEqual(kline["close"], 10.5)
        self.assertEqual(kline["hfq"]["close"], 10.5)
        self.assertEqual(kline["adj_factor"], 1.0)

    def test_attach_hfq_is_raw_times_factor(self):
        kline = {"date": "20250102", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0}
        KlineService._apply_qfq_from_event_info(
            KlineService.__new__(KlineService),
            kline,
            {
                "event": {"factor": 2.0, "qfq_anchor": 10.0, "raw_anchor": 10.0},
                "qfq_diff": 0.0,
                "is_adjusted": True,
            },
            factor_latest=2.0,
        )
        self.assertEqual(kline["raw"]["close"], 10.0)
        self.assertEqual(kline["hfq"]["close"], 20.0)
        self.assertEqual(kline["adj_factor"], 2.0)

    def test_global_offset_resolves_from_latest_anchor(self):
        events = [
            {
                "event_date": "20220721",
                "factor": 1.0216,
                "qfq_anchor": 4.23,
                "raw_anchor": 4.6,
            },
            {
                "event_date": "20250722",
                "factor": 1.1581,
                "qfq_anchor": 2.51,
                "raw_anchor": 2.56,
            },
        ]
        ctx = KlineService._resolve_global_qfq_context(events, factor_latest=1.1581)
        self.assertTrue(ctx["use_global_offset"])
        self.assertAlmostEqual(ctx["global_offset"], -0.05, places=4)

    def test_global_offset_on_latest_event_day(self):
        events = [
            {
                "id": "000001.SZ",
                "event_date": "20250105",
                "factor": 2.0,
                "qfq_anchor": 5.0,
                "raw_anchor": 10.0,
            }
        ]
        ctx = KlineService._resolve_global_qfq_context(events, factor_latest=2.0)
        qfq = KlineService._qfq_price_global_offset(
            10.0,
            factor_eff=2.0,
            factor_latest=2.0,
            global_offset=ctx["global_offset"],
        )
        self.assertAlmostEqual(qfq, 5.0, places=6)

    def test_mixed_scale_anchors_drop_offset_when_latest_raw_matches_qfq(self):
        events = [
            {
                "id": "600725.SH",
                "event_date": "20161228",
                "factor": 8.235,
                "qfq_anchor": 2.85,
                "raw_anchor": 5.70,
            }
        ]
        ctx = KlineService._resolve_global_qfq_context(
            events,
            factor_latest=8.235,
            latest_raw_close=2.41,
        )
        self.assertTrue(ctx["use_global_offset"])
        self.assertAlmostEqual(ctx["global_offset"], 0.0, places=6)
        qfq = KlineService._qfq_price_global_offset(
            2.41,
            factor_eff=8.235,
            factor_latest=8.235,
            global_offset=ctx["global_offset"],
        )
        self.assertAlmostEqual(qfq, 2.41, places=6)

    def test_unequal_anchors_keep_offset_when_latest_raw_matches_raw_anchor(self):
        events = [
            {
                "id": "0700.HK",
                "event_date": "20250105",
                "factor": 2.0,
                "qfq_anchor": 300.0,
                "raw_anchor": 150.0,
            }
        ]
        ctx = KlineService._resolve_global_qfq_context(
            events,
            factor_latest=2.0,
            latest_raw_close=150.0,
        )
        self.assertTrue(ctx["use_global_offset"])
        self.assertAlmostEqual(ctx["global_offset"], 150.0, places=6)
        qfq = KlineService._qfq_price_global_offset(
            150.0,
            factor_eff=2.0,
            factor_latest=2.0,
            global_offset=ctx["global_offset"],
        )
        self.assertAlmostEqual(qfq, 300.0, places=6)

    def test_global_offset_ignores_segment_qfq_diff(self):
        kline = {
            "id": "000001.SZ",
            "open": 10.0,
            "close": 10.0,
            "high": 10.5,
            "low": 9.5,
            "pre_close": 9.8,
        }
        events = [
            {
                "id": "000001.SZ",
                "event_date": "20250105",
                "factor": 2.0,
                "qfq_anchor": 5.0,
                "raw_anchor": 10.0,
                "qfq_diff": 99.0,
            }
        ]
        ctx = KlineService._resolve_global_qfq_context(events, factor_latest=2.0)
        info = {"event": events[0], "qfq_diff": 99.0}
        KlineService._apply_qfq_from_event_info(
            KlineService,
            kline,
            info,
            factor_latest=2.0,
            global_qfq_context=ctx,
        )
        self.assertAlmostEqual(kline["close"], 5.0)

    def test_apply_qfq_diff_fallback_only_without_anchors(self):
        kline = {
            "id": "000001.SZ",
            "close": 10.0,
            "open": 10.0,
            "high": 10.0,
            "low": 10.0,
            "pre_close": 10.0,
        }
        info = {
            "event": {
                "id": "000001.SZ",
                "event_date": "20250105",
                "factor": 2.0,
                "qfq_anchor": None,
                "raw_anchor": None,
                "qfq_diff": 1.5,
            },
            "qfq_diff": 1.5,
        }
        KlineService._apply_qfq_from_event_info(
            KlineService,
            kline,
            info,
            factor_latest=2.0,
            global_qfq_context={"use_global_offset": False, "global_offset": 0.0},
        )
        self.assertAlmostEqual(kline["close"], 11.5)

    def test_001227_ex_date_window_not_inflated(self):
        """兰州银行除权前不应再出现 ~2.70 的系统性偏高。"""
        dm = DataManager()
        rows = {
            r["date"]: r
            for r in dm.service.stock.kline.load_qfq_split(
                _EX_STOCK, "daily", _EX_WINDOW_START, _EX_WINDOW_END
            )
        }
        if _EX_CHECK_DATE not in rows:
            self.skipTest(
                f"demo 库无 {_EX_STOCK} {_EX_CHECK_DATE}（抽样包可缺此标的）"
            )
        self.assertLess(rows[_EX_CHECK_DATE]["close"], 2.6)
        self.assertGreater(rows[_EX_CHECK_DATE]["close"], 2.1)
        self.assertIn("raw", rows[_EX_CHECK_DATE])
        self.assertIn("close", rows[_EX_CHECK_DATE]["raw"])


if __name__ == "__main__":
    unittest.main()
