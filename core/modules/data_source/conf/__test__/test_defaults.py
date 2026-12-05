"""conf/defaults.yaml 与 runtime_defaults 对齐。"""

from __future__ import annotations

from core.modules.data_source.conf import defaults
from core.modules.data_source.core.runtime_defaults import KEEP_RUNS, WRITE_CHUNK_ROWS


def test_defaults_load() -> None:
    data = defaults()
    assert int(data["run_status"]["keep_runs"]) == KEEP_RUNS
    assert int(data["pipeline"]["write_chunk_rows"]) == WRITE_CHUNK_ROWS