"""Agent Lab CLI：本机 runs.jsonl 对照（默认关，见 NTQ_AGENT_LAB）。

用法::

    python -m core.modules.agent.evaluate.lab status
    python -m core.modules.agent.evaluate.lab tail [-n 20]
    python -m core.modules.agent.evaluate.lab tag -1 baseline
    python -m core.modules.agent.evaluate.lab compare baseline -1
"""

from __future__ import annotations

import argparse
import sys

from core.modules.agent.constants import DEBUG_ENV, LAB_ENV
from core.modules.agent.core.code.infra.lab.chain_log import (
    chains_path,
    debug_enabled,
)
from core.modules.agent.core.code.infra.lab.run_log import (
    compare_runs,
    format_compare,
    format_tail,
    lab_dir,
    lab_enabled,
    list_recent,
    runs_path,
    tag_run,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m core.modules.agent.evaluate.lab",
        description="Agent 调试 Lab：对照 runs.jsonl（产品默认关）",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="开关与落盘路径")
    p_tail = sub.add_parser("tail", help="最近若干条")
    p_tail.add_argument("-n", type=int, default=20, help="条数（默认 20）")
    p_tag = sub.add_parser("tag", help="给一条打标签")
    p_tag.add_argument("spec", help="id 前缀 / tag / 负索引如 -1")
    p_tag.add_argument("label", help="标签名，如 baseline")
    p_cmp = sub.add_parser("compare", help="两条对照")
    p_cmp.add_argument("a", help="基准：id / tag / -2")
    p_cmp.add_argument("b", help="对照：id / tag / -1")

    args = parser.parse_args(argv)
    if args.cmd == "status":
        on = lab_enabled()
        print(f"lab_enabled={on} env={LAB_ENV}")
        print(f"debug_enabled={debug_enabled()} env={DEBUG_ENV}")
        print(f"dir={lab_dir()}")
        print(f"runs={runs_path()}")
        print(f"chains={chains_path()}")
        print(
            "开法: export NTQ_AGENT_LAB=1 或 NTQ_AGENT_DEBUG=1"
            "  或  touch userspace/system/agent/lab/enabled"
        )
        return 0
    if args.cmd == "tail":
        print(format_tail(list_recent(max(1, int(args.n)))))
        return 0
    if args.cmd == "tag":
        row = tag_run(args.spec, args.label)
        if row is None:
            print("lab tag: 未找到该条", file=sys.stderr)
            return 1
        print(f"tagged id={row.get('id')} tag={row.get('tag')}")
        return 0
    if args.cmd == "compare":
        report = compare_runs(args.a, args.b)
        print(format_compare(report))
        return 0 if report.get("ok") else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
