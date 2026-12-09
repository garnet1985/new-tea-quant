"""Dev CLI command implementations."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterable, Sequence

from core.infra.project_context import ProjectContext


class DevHandlers:
    """Dev CLI command implementations."""

    @staticmethod
    def _repo_root() -> Path:
        return ProjectContext.path.get_project_root()

    @staticmethod
    def _pids_listening_on(port: int) -> list[int]:
        try:
            out = subprocess.run(
                ["lsof", "-ti", f":{port}", "-sTCP:LISTEN"],
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            print("需要 lsof（macOS / Linux）", file=sys.stderr)
            return []
        return [int(line) for line in out.stdout.splitlines() if line.strip().isdigit()]

    @staticmethod
    def _process_cmdline(pid: int) -> str:
        try:
            out = subprocess.run(
                ["ps", "-p", str(pid), "-o", "command="],
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            return ""
        return (out.stdout or "").strip()

    @staticmethod
    def kill_listeners_on_ports(
        ports: Iterable[int],
        *,
        ntq_only: bool = False,
    ) -> int:
        from core.infra.utils import Utils

        kill_process_group = Utils.process.kill_process_group
        root = DevHandlers._repo_root()
        fed_root = str((root / "core" / "ui" / "fed").resolve())
        repo_s = str(root)
        ntq_markers = (
            "core.bff.app",
            "react-scripts",
            "webpack",
            "webpack-dev-server",
            "launcher.py",
            "devcli.py",
            fed_root,
            repo_s,
        )
        killed = 0
        for port in ports:
            for attempt in range(2):
                pids = DevHandlers._pids_listening_on(port)
                if not pids:
                    break
                for pid in pids:
                    cmd = DevHandlers._process_cmdline(pid)
                    if ntq_only and cmd and not any(m in cmd for m in ntq_markers):
                        print(f"跳过 pid={pid}（非 NTQ UI）: {cmd[:120]}", flush=True)
                        continue
                    print(f"结束 pid={pid}（:{port}） {cmd[:100]}", flush=True)
                    try:
                        kill_process_group(pid, grace_sec=2.0 if attempt == 0 else 0.5)
                        killed += 1
                    except ProcessLookupError:
                        pass
                deadline = time.time() + 8.0
                while time.time() < deadline and DevHandlers._pids_listening_on(port):
                    time.sleep(0.25)
                if not DevHandlers._pids_listening_on(port):
                    break
        return killed

    @staticmethod
    def cmd_ui_kill(args: argparse.Namespace) -> int:
        from core.infra.project_context import ProjectContext

        ports = (
            tuple(args.port)
            if args.port
            else ProjectContext.config.get_ui_listen_ports()
        )
        n = DevHandlers.kill_listeners_on_ports(ports, ntq_only=args.ntq_only)
        if n == 0:
            print(f"端口 {list(ports)} 上无监听进程。", flush=True)
        return 0

    @staticmethod
    def cmd_version(_args: argparse.Namespace) -> int:
        from core.system import system_meta

        print(f"NTQ Core Version: {system_meta.version}")
        print(f"Release Date: {system_meta.release_date}")
        return 0

    @staticmethod
    def cmd_ui(args: argparse.Namespace) -> int:
        launcher = DevHandlers._repo_root() / "launcher.py"
        if not launcher.is_file():
            print(f"缺少 {launcher}", file=sys.stderr)
            return 1
        if args.kill_first:
            from core.infra.project_context import ProjectContext

            DevHandlers.kill_listeners_on_ports(
                ProjectContext.config.get_ui_listen_ports(),
                ntq_only=False,
            )
        cmd = [sys.executable, str(launcher), "-d", *args.forward]
        print("启动: " + " ".join(cmd), flush=True)
        env = os.environ.copy()
        env["NTQ_OPEN_BROWSER"] = "0"
        try:
            return subprocess.run(cmd, cwd=str(DevHandlers._repo_root()), env=env).returncode
        except KeyboardInterrupt:
            return 130

    @staticmethod
    def cmd_check_import(args: argparse.Namespace) -> int:
        cmd = [sys.executable, "-m", "core.modules.cli.dev.scripts.minimal_import_check", *args.forward]
        return subprocess.run(cmd, cwd=str(DevHandlers._repo_root())).returncode

    @staticmethod
    def cmd_clear_global_cache(_args: argparse.Namespace) -> int:
        from core.modules.cli.dev.scripts.temp_cleanup import TempCleanup

        TempCleanup.clear_userspace_ntq_dir()
        print("userspace/.ntq 已清理。", flush=True)
        return 0

    @staticmethod
    def cmd_clear_strategy_cache(_args: argparse.Namespace) -> int:
        from core.modules.cli.dev.scripts.temp_cleanup import TempCleanup

        TempCleanup.clear_strategy_results_disk()
        print("策略 results/ 已清理。", flush=True)
        return 0

    @staticmethod
    def cmd_data_export_init(args: argparse.Namespace) -> int:
        from core.infra.setup import Setup

        try:
            from core.modules.data_manager.setup_bridge import wire_setup_data_session

            wire_setup_data_session()
        except ImportError:
            pass
        # export_demo_data / main 内已 normalize 前导 ``--``
        return Setup.artifacts.export_demo_data(getattr(args, "forward", None) or [])

    @staticmethod
    def cmd_userspace_package(args: argparse.Namespace) -> int:
        return DevHandlers._package_userspace_with_updater(
            write_zip=not getattr(args, "no_zip", False)
        )

    @staticmethod
    def _package_userspace_with_updater(*, write_zip: bool) -> int:
        from core.infra.project_context import ProjectContext
        from core.infra.updater import Updater
        from core.infra.setup import Setup

        dest = ProjectContext.path.get_updater_directory()
        notes = Updater.runtime.sync_orchestrator(dest)
        for line in notes:
            print(f"  · sync updater → {line}", flush=True)
        return Setup.artifacts.package_userspace(write_zip=write_zip)

    @staticmethod
    def cmd_db_checkpoint(args: argparse.Namespace) -> int:
        from core.infra.db.contracts import DatabaseManager
        from core.infra.project_context import ProjectContext

        recover = bool(getattr(args, "recover_corrupt_wal", False))
        config = None
        if recover:
            config = dict(ProjectContext.config.load_database_config())
            duck = dict(config.get("duckdb") or {})
            duck["recover_wal_on_replay_failure"] = True
            config["duckdb"] = duck
            print(
                "已启用 recover_wal_on_replay_failure：损坏的 .wal 将在打开失败时被删除后重试。",
                flush=True,
            )

        db = DatabaseManager(config=config, is_verbose=True)
        try:
            db.initialize()
        except RuntimeError as exc:
            print(f"无法打开数据库: {exc}", flush=True)
            print(
                "若提示 WAL 回放失败，可确认无 renew 进程后执行:\n"
                "  python devcli.py dbc --recover",
                flush=True,
            )
            return 1

        if recover:
            print(
                "数据库已打开。"
                " 若上方出现「WAL 回放失败…将删除…后重试」，表示已自动丢弃损坏 .wal 并成功重连（非最终失败）。",
                flush=True,
            )

        try:
            if str(db.config.get("database_type", "")).lower() != "duckdb":
                print("当前 database_type 不是 duckdb，跳过。", flush=True)
                return 1
            from core.infra.db import Db

            eng = db.engine
            settings = getattr(eng, "_duckdb_settings", None)
            paths = {}
            if settings is not None:
                paths = {d: cfg.db_path for d, cfg in settings.domains.items()}
            results = db.checkpoint_duckdb()
            print(f"CHECKPOINT 目标: {paths}", flush=True)
            for domain, ok in sorted(results.items()):
                print(f"  {domain}: {'ok' if ok else 'failed'}", flush=True)
            db_dir = None
            if settings is not None:
                for cfg in settings.domains.values():
                    if cfg.db_path:
                        db_dir = Path(Db.duckdb.resolve_db_path(cfg.db_path)).parent
                        break
            remaining = sorted(db_dir.glob("*.duckdb.wal")) if db_dir and db_dir.is_dir() else []
            if remaining:
                print("仍存在的 WAL 文件:", flush=True)
                for p in remaining:
                    print(f"  {p}", flush=True)
            else:
                print("未发现残留 .wal 文件。", flush=True)
            return 0 if results and all(results.values()) else (1 if results else 0)
        finally:
            db.close()

    @staticmethod
    def cmd_sample_stock_pool(args: argparse.Namespace) -> int:
        from core.modules.cli.dev.scripts.sample_stock_list import SampleStockList

        verbose = bool(getattr(args, "verbose", False))
        return SampleStockList.activate(int(args.count), verbose=verbose)

    @staticmethod
    def cmd_pool_clear(_args: argparse.Namespace) -> int:
        from core.modules.cli.dev.scripts.sample_stock_list import SampleStockList

        return SampleStockList.deactivate()

    @staticmethod
    def cmd_pack(args: argparse.Namespace) -> int:
        from core.modules.cli.dev.scripts.publish_prep import PublishPrepOptions, run_publish_prep

        return run_publish_prep(
            PublishPrepOptions(
                version=args.version,
                check_only=args.check_only,
                skip_tests=args.skip_tests,
                skip_ic=args.skip_ic,
                skip_fed_build=args.skip_fed_build,
                skip_py311=args.skip_py311,
                package_userspace=getattr(args, "package_userspace", False),
                skip_dep_check=getattr(args, "skip_dep_check", False),
                skip_icon_check=getattr(args, "skip_icon_check", False),
            )
        )

    @staticmethod
    def cmd_check_deps(args: argparse.Namespace) -> int:
        """依赖风险检测命令（可独立运行）"""
        from core.modules.cli.dev.scripts.dependency_risk import run_dependency_check

        verbose = getattr(args, 'verbose', False)
        return run_dependency_check(verbose=verbose)

    @staticmethod
    def cmd_fed_build(_args: argparse.Namespace) -> int:
        """FED 前端生产构建（``core/ui/fed`` → ``npm run build``）。"""
        from core.modules.cli.dev.scripts.publish_prep.publish_prep import run_fed_build

        return run_fed_build()

    @staticmethod
    def _normalize_be_perf_db(raw: str) -> str:
        key = str(raw or "duckdb").strip().lower()
        if key == "pgsql":
            return "postgresql"
        if key in {"duckdb", "mysql", "postgresql"}:
            return key
        raise SystemExit(f"未知 --db {raw!r}")

    @staticmethod
    def _be_perf_prepare(db: str, *, mode: str) -> int:
        from core.modules.backtest_engine import BacktestEngine

        if db not in {"duckdb", "mysql", "postgresql"}:
            print(f"--db {db} 不支持（可选 duckdb / mysql / postgresql）。", flush=True)
            return 2
        label = "entity" if mode == "entity_based" else "slice"
        print(
            f"be_perf_{label}: db={db} mode={mode}\n"
            f"  阶段: [1/2] 注入临时库（{db}）→ [2/2] 分档跑基准（25%/50%/100%）\n"
            "  长时间无输出时看子阶段进度行（[db_creation]/[test]）",
            flush=True,
        )
        print(
            f"[be_perf 1/2] seed {db}（--reuse；数据规模不一致则重建）…",
            flush=True,
        )
        BacktestEngine.Bench.seed_db(db, reuse=True)
        print(f"[be_perf 2/2] 跑基准策略分档（{mode}）…", flush=True)
        return 0

    @staticmethod
    def cmd_be_perf_entity(args: argparse.Namespace) -> int:
        """BE entity_based 性能基准（固定策略 test_strategies/entity_based）。"""
        from core.modules.backtest_engine import BacktestEngine

        db = DevHandlers._normalize_be_perf_db(getattr(args, "db", "duckdb"))
        rc = DevHandlers._be_perf_prepare(db, mode="entity_based")
        if rc != 0:
            return int(rc)
        return int(BacktestEngine.Bench.run("entity_based", db=db))

    @staticmethod
    def cmd_be_perf_slice(args: argparse.Namespace) -> int:
        """BE slice_based 性能基准（固定策略 test_strategies/slice_based）。"""
        from core.modules.backtest_engine import BacktestEngine

        db = DevHandlers._normalize_be_perf_db(getattr(args, "db", "duckdb"))
        rc = DevHandlers._be_perf_prepare(db, mode="slice_based")
        if rc != 0:
            return int(rc)
        return int(BacktestEngine.Bench.run("slice_based", db=db))

    @staticmethod
    def cmd_be_perf_clear(args: argparse.Namespace) -> int:
        """Remove BE __performance__ generated artifacts."""
        from core.modules.backtest_engine import BacktestEngine

        _ = args
        print("be_perf_clear: cleaning BE __performance__ (--all)", flush=True)
        return int(BacktestEngine.Bench.clear_all())

    @staticmethod
    def cmd_agent_try(args: argparse.Namespace) -> int:
        """试跑一轮：打印 Nav 意图，再按队列执行并打印回复。

        原则：凡走 ``Provider=ntq`` 的远端补全都扣猫粮（生产与本机 Drupal 同一套 settle）。
        ``--regex`` / BYOK 不打 NTQ 远端，不扣 NTQ 猫粮。
        """
        import uuid

        from core.modules.agent_legacy.contracts import AgentError
        from core.modules.agent_legacy.core.code.conf.conf import (
            PIPELINE_MAX_STEPS,
            PRODUCT_PROVIDER_ID,
        )
        from core.modules.agent_legacy.core.code.executor.dispatch import run_queue
        from core.modules.agent_legacy.core.code.executor.shared.turn_context import (
            reset_turn_id,
            set_turn_id,
        )
        from core.modules.agent_legacy.core.code.memory.session_store import clear_session
        from core.modules.agent_legacy.core.code.nav.router import route
        from core.modules.agent_legacy.core.code.provider.provider import resolve_provider
        from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog

        text = str(getattr(args, "message", None) or "").strip()
        if not text:
            print(
                '用法: python devcli.py at "一句话" '
                "[--regex|--provider ID] [--session ID] [--clear]",
                file=sys.stderr,
            )
            return 2

        sid = str(getattr(args, "session", None) or "devcli_at").strip() or "devcli_at"
        if bool(getattr(args, "clear", False)):
            clear_session(sid)
            print(f"已清空会话 {sid}", flush=True)

        use_regex = bool(getattr(args, "regex", False))
        provider_id = str(getattr(args, "provider", None) or "").strip() or None
        provider = resolve_provider(provider_id)
        if not use_regex and not provider.available:
            print(
                provider.unavailable_reason
                or "当前 Provider 不可用。固定文案可用 --regex。",
                file=sys.stderr,
            )
            return 1

        pid = provider.id if provider.available else (provider_id or PRODUCT_PROVIDER_ID)
        site_base, loopback = DevHandlers._agent_try_site()
        mode = "regex" if use_regex else None
        billing: dict = {"catfood_spent": 0.0, "balance": None}
        turn_id = ""
        turn_token = None
        # ntq 通道无论生产还是本机 Drupal，都走正式 turn settle，不留免费口。
        if not use_regex and pid == PRODUCT_PROVIDER_ID:
            turn_id = str(uuid.uuid4())
            billing["turn_id"] = turn_id
            turn_token = set_turn_id(turn_id)

        closed = False
        try:
            print(f"session: {sid}")
            print(f"nav: {'regex' if use_regex else 'model'}")
            print(f"provider: {pid}")
            print(f"site: {site_base}" + (" (loopback)" if loopback else ""))
            print(DevHandlers._agent_try_billing_hint(pid, use_regex, loopback))

            decision = route(
                text,
                provider_id=pid,
                mode=mode,
                billing=billing,
                session_id=sid,
            )
            print(f"intent: {decision.kind}")
            print(f"queue: {', '.join(decision.queue)}")
            print(f"tone: {decision.tone}")
            print("plan:")
            if not decision.plan:
                print("  (empty)")
            else:
                for item in decision.plan:
                    cont = " continues=true" if item.continues else ""
                    print(f"  {item.i}. {item.action}{cont}")
                    slice_text = str(item.text or "").strip() or text
                    print(f"     {slice_text}")

            if "redline" in decision.queue:
                DevHandlers._print_redline_diag(text, sid)

            print()
            print("reply:")
            reply, handoff = run_queue(
                ToolCatalog(),
                decision,
                text,
                steps=PIPELINE_MAX_STEPS,
                session_id=sid,
                provider_id=pid,
                billing=billing,
            )
            if turn_id:
                DevHandlers._agent_try_close_turn(
                    turn_id,
                    question=text,
                    billing=billing,
                    abort=False,
                )
                closed = True
            shown = str(reply or "").strip()
            print(shown if shown else "(空回复)")
            print()
            DevHandlers._print_agent_try_exec(billing, handoff=bool(handoff))
            return 0
        except AgentError as exc:
            if turn_id and not closed:
                DevHandlers._agent_try_close_turn(
                    turn_id,
                    question=text,
                    billing=billing,
                    abort=True,
                )
                closed = True
            print(str(exc), file=sys.stderr)
            return 1
        except Exception as exc:
            if turn_id and not closed:
                DevHandlers._agent_try_close_turn(
                    turn_id,
                    question=text,
                    billing=billing,
                    abort=True,
                )
                closed = True
            if not provider.available:
                print(
                    f"执行需要可用 Provider（当前不可用）。{exc}",
                    file=sys.stderr,
                )
                return 1
            raise
        finally:
            reset_turn_id(turn_token)

    @staticmethod
    def _agent_try_site() -> tuple[str, bool]:
        try:
            from userspace.modules.ntq_external.conf.site_target import (
                base_url,
                is_loopback_base,
            )

            return base_url(), bool(is_loopback_base())
        except Exception:
            return "(unknown)", False

    @staticmethod
    def _agent_try_billing_hint(pid: str, use_regex: bool, loopback: bool) -> str:
        from core.modules.agent_legacy.core.code.conf.conf import PRODUCT_PROVIDER_ID

        if use_regex:
            return "billing: local regex（不打远端 · 不扣猫粮）"
        if pid != PRODUCT_PROVIDER_ID:
            return f"billing: BYOK `{pid}`（用户自备 Key · 不扣 NTQ 猫粮）"
        where = "本机 Drupal" if loopback else "生产官网"
        return f"billing: ntq → {where}（远端补全扣付费猫粮 · turn settle）"

    @staticmethod
    def _agent_try_close_turn(
        turn_id: str,
        *,
        question: str,
        billing: dict,
        abort: bool,
    ) -> None:
        from core.modules.agent_legacy.core.code.executor.shared.complete import (
            apply_turn_settlement,
        )

        try:
            from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
            from userspace.modules.ntq_external.ai import member_channel

            if not ntq_enabled() or not member_channel.member_token():
                if abort:
                    billing["catfood_spent"] = 0.0
                return
            if abort:
                snap = member_channel.abort_turn(
                    turn_id, question=question, outcome="error"
                )
                apply_turn_settlement(billing, snap, aborted=True)
                return
            snap = member_channel.settle_turn(
                turn_id, question=question, outcome="ok"
            )
            if isinstance(snap, dict) and snap.get("ok"):
                apply_turn_settlement(billing, snap, aborted=False)
            elif isinstance(snap, dict) and (snap.get("error") or "") == "not_found":
                billing["catfood_spent"] = 0.0
        except Exception:
            if abort:
                billing["catfood_spent"] = 0.0

    @staticmethod
    def _print_agent_try_exec(billing: dict, *, handoff: bool) -> None:
        """打印执行管线、工具/路径、补全次数与猫粮。"""
        print("exec:")
        acts = billing.get("_acts")
        if not isinstance(acts, list) or not acts:
            print("  (none)")
        else:
            for index, row in enumerate(acts, start=1):
                if not isinstance(row, dict):
                    continue
                action = str(row.get("action") or "?")
                lane = str(row.get("lane") or "")
                print(f"  {index}. {action}")
                tools = row.get("tools") if isinstance(row.get("tools"), list) else []
                if tools:
                    paths = DevHandlers._paths_from_tools(tools)
                    print(
                        f"     paths: {', '.join(paths)}"
                        if paths
                        else "     paths: (工具未映射到找答案路径)"
                    )
                    print(f"     tools: {', '.join(str(t) for t in tools)}")
                elif lane == "fixed" or lane.endswith(".fixed"):
                    print("     paths: (固定文案)")
                elif lane == "explain.arch" or action == "explain_arch":
                    print("     paths: 核心内置文档（架构 allowlist）")
                    print("     tools: (none · 注入摘录)")
                elif lane.startswith("explain.") or action == "explain":
                    print("     paths: (模型直答 · 未调用 wiki/互联网/用户代码/核心…)")
                    print("     tools: (none)")
                else:
                    print("     tools: (none)")
                if lane and lane not in {"fixed"} and not lane.endswith(".fixed"):
                    print(f"     lane: {lane}")
                if row.get("handoff"):
                    print("     handoff: work")

        ask_count = int(billing.get("ask_count") or 0)
        ask_log = billing.get("ask_log") if isinstance(billing.get("ask_log"), list) else []
        by_phase: dict[str, int] = {}
        by_intent: dict[str, int] = {}
        for item in ask_log:
            if not isinstance(item, dict):
                continue
            phase = str(item.get("phase") or "local")
            intent = str(item.get("intent") or "-") or "-"
            by_phase[phase] = by_phase.get(phase, 0) + 1
            if phase == "act" or intent not in {"", "-"}:
                key = intent if intent not in {"", "-"} else phase
                by_intent[key] = by_intent.get(key, 0) + 1
        phase_bits = [f"{k}={v}" for k, v in sorted(by_phase.items())]
        intent_bits = [f"{k}={v}" for k, v in sorted(by_intent.items())]
        ask_line = f"asks: {ask_count}"
        if phase_bits:
            ask_line += f"  ({', '.join(phase_bits)})"
        print(ask_line)
        if intent_bits and any(k != "navigate" for k in by_intent):
            print(f"intents: {', '.join(intent_bits)}")

        meta = [
            f"handoff={handoff}",
            f"mode={'work' if handoff else 'ask'}",
        ]
        spent = billing.get("catfood_spent")
        if spent is not None:
            meta.append(f"catfood_spent={spent}")
        balance = billing.get("balance")
        if balance is not None:
            meta.append(f"balance={balance}")
        print(f"[{' · '.join(meta)}]")

    @staticmethod
    def _paths_from_tools(tools: list) -> list[str]:
        """工具名 → 找答案路径（与 explain 路径表一致；核心代码暂无工具）。"""
        order = (
            ("wiki（本地文档）", ("search_wiki",)),
            ("策略 settings 核验", ("lookup_settings_field",)),
            ("产品版本", ("lookup_product_version",)),
            (
                "核心模块文档",
                (
                    "lookup_framework_index",
                    "list_module_docs",
                    "search_module_docs",
                    "read_module_doc",
                ),
            ),
            ("用户代码", ("list_dir", "search_files", "read_file")),
            ("核心代码", ("search_core_code", "read_core_code")),
            ("互联网", ("web_search", "read_url")),
            (
                "产出物",
                (
                    "read_execution_report",
                    "read_scan_report",
                    "read_attribution_report",
                    "read_rolling_report",
                    "read_progress",
                ),
            ),
            ("报价", ("get_spot_quote",)),
        )
        names: set[str] = set()
        for raw in tools:
            token = str(raw or "").strip()
            for suffix in ("✓", "✗"):
                if token.endswith(suffix):
                    token = token[: -len(suffix)]
            if token:
                names.add(token)
        found: list[str] = []
        for label, keys in order:
            if any(key in names for key in keys):
                found.append(label)
        return found

    @staticmethod
    def _print_redline_diag(text: str, session_id: str) -> None:
        from core.modules.agent_legacy.core.code.executor.redline.motives import (
            REDLINE_TYPE_LABELS,
            detect_redline_type,
        )
        from core.modules.agent_legacy.core.code.executor.redline.refuse_guide import (
            should_hard_refuse,
        )
        from core.modules.agent_legacy.core.code.memory.dialogue_memory import (
            KEY_REDLINE_TYPES,
            get_dialogue_memory,
        )

        kind = detect_redline_type(text)
        hard = should_hard_refuse(text, session_id=session_id)
        guided = get_dialogue_memory(session_id).get(KEY_REDLINE_TYPES) or []
        label = REDLINE_TYPE_LABELS.get(kind, kind)
        print(f"redline_type: {kind} ({label})")
        print(f"refuse: {'hard' if hard else 'soft+guide'}")
        if guided:
            print(f"already_guided: {', '.join(str(x) for x in guided)}")
        if hard and kind in guided:
            print(
                "note: 这一类本会话已引导过；要看软拒+引导请加 --clear",
                flush=True,
            )

    @staticmethod
    def normalize_forward(rest: Sequence[str]) -> list[str]:
        rest = list(rest)
        if rest[:1] == ["--"]:
            return rest[1:]
        return rest

