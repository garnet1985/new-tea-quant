#!/usr/bin/env python3
"""对齐根目录 API.md 的契约测试。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pytest

from core.infra.utils import Utils
from core.infra.utils.contracts import PERIOD_DAY, PERIOD_MONTH

pytestmark = pytest.mark.force_run


class TestUtilsApi(unittest.TestCase):
    def test_facade_export(self):
        import core.infra.utils as pkg

        self.assertEqual(pkg.__all__, ["Utils"])
        self.assertTrue(hasattr(Utils, "date"))
        self.assertTrue(hasattr(Utils, "types"))
        self.assertTrue(hasattr(Utils, "io"))
        self.assertTrue(hasattr(Utils, "math"))
        self.assertTrue(hasattr(Utils, "markdown"))
        self.assertTrue(hasattr(Utils, "locale"))
        self.assertTrue(hasattr(Utils, "pkg"))
        self.assertTrue(callable(Utils.locale.is_china))
        self.assertTrue(callable(Utils.pkg.use_china_mirror))
        self.assertTrue(callable(Utils.pkg.pip_args))
        self.assertTrue(callable(Utils.pkg.run_pip))
        self.assertTrue(callable(Utils.pkg.npm_env))
        self.assertTrue(callable(Utils.net.urlopen_https))
        self.assertTrue(callable(Utils.net.https_context))
        self.assertTrue(callable(Utils.io.atomic_write_bytes))
        self.assertTrue(callable(Utils.io.atomic_write_json))
        self.assertTrue(hasattr(Utils, "process"))
        self.assertTrue(callable(Utils.process.kill_process_group))
        self.assertTrue(callable(Utils.source.syntax_error))
        self.assertEqual(Utils.source.syntax_error("x = 1\n", "a.py"), "")
        self.assertNotEqual(Utils.source.syntax_error("def x(\n", "a.py"), "")
        self.assertTrue(Utils.source.valid_folder_key("demo/rsi_v1"))
        self.assertFalse(Utils.source.valid_folder_key("demo/rsi_v1", single_segment=True))
        self.assertEqual(Utils.source.unique(["a", "", "a", "b"]), ["a", "b"])
        self.assertTrue(callable(Utils.process.install_interrupt_force_exit))
        self.assertTrue(callable(Utils.is_china))
        self.assertIsInstance(Utils.locale.is_china(), bool)
        self.assertEqual(Utils.is_china(), Utils.locale.is_china())

    def test_markdown_template_fill(self):
        mgr = Utils.markdown.from_text("t={{:wall_clock_seconds}}")
        mgr.fill("wall_clock_seconds", "3s")
        self.assertEqual(mgr.render(), "t=3s")

    def test_date_today_and_normalize(self):
        today = Utils.date.today()
        self.assertEqual(len(today), 8)
        self.assertEqual(Utils.date.normalize_str("2024-01-15"), "20240115")

    def test_types_is_dict_and_deep_merge(self):
        self.assertTrue(Utils.types.is_dict({"a": 1}))
        merged = Utils.types.deep_merge({"a": 1, "b": {"c": 2}}, {"b": {"d": 3}})
        self.assertEqual(merged["b"]["c"], 2)
        self.assertEqual(merged["b"]["d"], 3)

    def test_io_csv_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "t.csv"
            Utils.io.write_dicts_to_csv(path, [{"a": 1, "b": 2}])
            rows = Utils.io.read_csv_to_dicts(path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["a"], "1")

    def test_io_atomic_write_json_and_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            json_path = root / "sub" / "a.json"
            Utils.io.atomic_write_json(json_path, {"k": 1}, trailing_newline=True)
            self.assertTrue(json_path.is_file())
            self.assertIn('"k": 1', json_path.read_text(encoding="utf-8"))
            bin_path = root / "b.bin"
            Utils.io.atomic_write_bytes(bin_path, b"PK\x03\x04")
            self.assertEqual(bin_path.read_bytes(), b"PK\x03\x04")

    def test_math_deterministic(self):
        a = Utils.math.deterministic_unit_float("x", 1)
        b = Utils.math.deterministic_unit_float("x", 1)
        self.assertEqual(a, b)
        self.assertGreaterEqual(a, 0.0)
        self.assertLess(a, 1.0)

    def test_contracts_period(self):
        self.assertEqual(PERIOD_DAY, "day")
        self.assertEqual(PERIOD_MONTH, "month")
        self.assertEqual(Utils.date.PERIOD_DAY, PERIOD_DAY)


if __name__ == "__main__":
    unittest.main()
