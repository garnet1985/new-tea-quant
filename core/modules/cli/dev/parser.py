"""Argparse for flat ``devcli`` commands."""

from __future__ import annotations

import argparse

from core.modules.cli.dev.handlers import DevHandlers
from core.modules.cli.dev.commands import DevCommands
from core.modules.cli.dev.help_text import DEVCLI_COMMAND_REFERENCE
from core.modules.cli.shared.help_format import HelpTextOnlyParser

class DevParser:
    """Dev CLI argparse builder / parser."""

    @staticmethod
    def build_parser() -> argparse.ArgumentParser:
        parser = HelpTextOnlyParser(
            prog="devcli.py",
            help_text=DEVCLI_COMMAND_REFERENCE,
        )
        parser.add_argument(
            "--verbose",
            action="store_true",
            help="开发日志（DEBUG）。默认不输出，只保留命令结果和警告",
        )

        sub = parser.add_subparsers(
            dest="command",
            required=False,
            metavar="COMMAND",
            parser_class=argparse.ArgumentParser,
        )

        sub.add_parser("version", help="显示 core 版本").set_defaults(handler=DevHandlers.cmd_version)

        p_ui = sub.add_parser("ui", help="启动本地 UI（launcher -d）")
        p_ui.add_argument("--kill-first", action="store_true")
        p_ui.add_argument("forward", nargs=argparse.REMAINDER)
        p_ui.set_defaults(handler=DevHandlers.cmd_ui)

        p_uk = sub.add_parser(
            "ui_kill",
            aliases=DevCommands.aliases_for("ui_kill"),
            help="结束 UI 端口监听",
        )
        p_uk.add_argument("--ntq-only", action="store_true")
        p_uk.add_argument("--port", type=int, action="append")
        p_uk.set_defaults(handler=DevHandlers.cmd_ui_kill)

        p_ic = sub.add_parser(
            "check_import",
            aliases=DevCommands.aliases_for("check_import"),
            help="UI 最小依赖 import 冒烟",
        )
        p_ic.add_argument("forward", nargs=argparse.REMAINDER)
        p_ic.set_defaults(handler=DevHandlers.cmd_check_import)

        sub.add_parser(
            "clear_global_cache",
            aliases=DevCommands.aliases_for("clear_global_cache"),
            help="清理 userspace/.ntq",
        ).set_defaults(handler=DevHandlers.cmd_clear_global_cache)

        sub.add_parser(
            "clear_strategy_cache",
            aliases=DevCommands.aliases_for("clear_strategy_cache"),
            help="清理各策略 results/ 目录",
        ).set_defaults(handler=DevHandlers.cmd_clear_strategy_cache)

        p_dbc = sub.add_parser(
            "db_checkpoint",
            aliases=DevCommands.aliases_for("db_checkpoint"),
            help="DuckDB WAL 合并",
        )
        p_dbc.add_argument(
            "--recover",
            dest="recover_corrupt_wal",
            action="store_true",
            help="WAL 损坏时删除 .wal 后重试",
        )
        p_dbc.set_defaults(handler=DevHandlers.cmd_db_checkpoint)

        p_ex = sub.add_parser(
            "data_export_init",
            aliases=DevCommands.aliases_for("data_export_init"),
            help="导出安装/会员数据包（--demo/--member/--full；无参数显示帮助）",
        )
        p_ex.add_argument("forward", nargs=argparse.REMAINDER)
        p_ex.set_defaults(handler=DevHandlers.cmd_data_export_init)

        p_pu = sub.add_parser(
            "userspace_package",
            aliases=DevCommands.aliases_for("userspace_package"),
            help="同步 init userspace + zip",
        )
        p_pu.add_argument("--no-zip", action="store_true")
        p_pu.set_defaults(handler=DevHandlers.cmd_userspace_package)

        p_pack = sub.add_parser(
            "pack",
            aliases=DevCommands.aliases_for("pack"),
            help="版本发布检查流水线",
        )
        p_pack.add_argument("--version", required=True, help="目标版本 X.Y.Z 或 vX.Y.Z")
        p_pack.add_argument("--check-only", action="store_true")
        p_pack.add_argument("--skip-tests", action="store_true")
        p_pack.add_argument("--skip-ic", action="store_true")
        p_pack.add_argument("--skip-fed-build", action="store_true")
        p_pack.add_argument("--skip-py311", action="store_true")
        p_pack.add_argument(
            "--package-userspace",
            action="store_true",
            help="检查通过后打包 init userspace",
        )
        p_pack.add_argument(
            "--skip-dep-check",
            action="store_true",
            help="跳过依赖安装风险检测（Windows 兼容性、未使用依赖等）",
        )
        p_pack.add_argument(
            "--skip-icon-check",
            action="store_true",
            help="跳过裸状态 emoji 扫描（应使用 IconService / i()）",
        )
        p_pack.set_defaults(handler=DevHandlers.cmd_pack)

        p_cd = sub.add_parser(
            "check_deps",
            aliases=DevCommands.aliases_for("check_deps"),
            help="依赖安装风险检测（Windows 兼容性、未使用依赖等）",
        )
        p_cd.add_argument("--verbose", "-v", action="store_true", help="显示详细信息")
        p_cd.set_defaults(handler=DevHandlers.cmd_check_deps)

        sub.add_parser(
            "fed_build",
            aliases=DevCommands.aliases_for("fed_build"),
            help="FED 前端生产构建（core/ui/fed：npm run build）",
        ).set_defaults(handler=DevHandlers.cmd_fed_build)

        p_ssp = sub.add_parser(
            "sample_stock_pool",
            aliases=DevCommands.aliases_for("sample_stock_pool"),
            help="分层抽样 N 只股票并激活样本名单",
        )
        p_ssp.add_argument("count", type=int)
        p_ssp.set_defaults(handler=DevHandlers.cmd_sample_stock_pool)

        sub.add_parser(
            "pool_clear",
            aliases=DevCommands.aliases_for("pool_clear"),
            help="取消样本股票名单（恢复全量 renew）",
        ).set_defaults(handler=DevHandlers.cmd_pool_clear)

        for long_name, handler, help_text in (
            (
                "be_perf_entity",
                DevHandlers.cmd_be_perf_entity,
                "BE entity_based 性能基准（test_strategies/entity_based）",
            ),
            (
                "be_perf_slice",
                DevHandlers.cmd_be_perf_slice,
                "BE slice_based 性能基准（test_strategies/slice_based）",
            ),
        ):
            p = sub.add_parser(
                long_name,
                aliases=DevCommands.aliases_for(long_name),
                help=help_text,
            )
            p.add_argument(
                "--db",
                default="duckdb",
                choices=["duckdb", "mysql", "pgsql", "postgresql"],
                help="临时库引擎（默认 duckdb；mysql/pgsql 读 userspace 配置）",
            )
            p.set_defaults(handler=handler)

        sub.add_parser(
            "be_perf_clear",
            aliases=DevCommands.aliases_for("be_perf_clear"),
            help="清理 BE __performance__ 生成物（.db 临时库 / results/_local）",
        ).set_defaults(handler=DevHandlers.cmd_be_perf_clear)

        p_at = sub.add_parser(
            "agent_try",
            aliases=DevCommands.aliases_for("agent_try"),
            help="试跑 Agent：打印意图与回复（at）",
        )
        p_at.add_argument(
            "message",
            nargs="?",
            default=None,
            metavar="MESSAGE",
            help="用户原话",
        )
        p_at.add_argument(
            "--regex",
            action="store_true",
            help="分流强制用正则兜底（不叫分类模型；不扣猫粮）",
        )
        p_at.add_argument(
            "--provider",
            type=str,
            default=None,
            metavar="ID",
            help="本轮 Provider（BYOK id 不扣 NTQ 猫粮；生产 ntq 需 --ntq）",
        )
        p_at.add_argument(
            "--ntq",
            action="store_true",
            help="允许打生产官网 ntq（navigate/act 扣付费猫粮并 settle）",
        )
        p_at.add_argument(
            "--session",
            type=str,
            default="devcli_at",
            metavar="ID",
            help="会话名（默认 devcli_at，便于连测红线）",
        )
        p_at.add_argument(
            "--clear",
            action="store_true",
            help="跑之前先清空该会话",
        )
        p_at.set_defaults(handler=DevHandlers.cmd_agent_try)

        return parser

    @staticmethod
    def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
        from core.modules.cli.dev.abbrev import DevAbbrev

        expanded = DevAbbrev.expand_argv(argv or [])
        parser = DevParser.build_parser()
        args = parser.parse_args(expanded)

        if args.command is None:
            args.command = DevCommands.DEFAULT_COMMAND

        if getattr(args, "handler", None) is None and args.command == DevCommands.DEFAULT_COMMAND:
            args.handler = DevHandlers.cmd_version

        if hasattr(args, "forward"):
            args.forward = DevHandlers.normalize_forward(args.forward or [])
        return args

