"""Setup 门面 — env / runtime / artifacts / meta / trace / types。

方法内懒导入，避免 ``from core.infra.setup import Setup`` 拉起 UI 启动链。
CLI / install.py / launcher.py / BFF 只应依赖本门面，不深挖 steps/scripts。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from core.infra.setup.contracts import (
    AppEntry,
    CliInstallScope,
    InstallEntry,
    InstallProfileName,
    LIST_STATUS_LABELS,
    MEMBER_MANIFEST_NAME,
    MIN_PER_STRATUM,
    SAMPLE_RANDOM_SEED,
    SamplingReport,
    StockUniverseRow,
    TARGET_STOCK_COUNT,
)


class TypesNamespace:
    InstallProfileName = InstallProfileName
    CliInstallScope = CliInstallScope
    InstallEntry = InstallEntry
    AppEntry = AppEntry
    MEMBER_MANIFEST_NAME = MEMBER_MANIFEST_NAME
    LIST_STATUS_LABELS = LIST_STATUS_LABELS
    MIN_PER_STRATUM = MIN_PER_STRATUM
    SAMPLE_RANDOM_SEED = SAMPLE_RANDOM_SEED
    TARGET_STOCK_COUNT = TARGET_STOCK_COUNT
    SamplingReport = SamplingReport
    StockUniverseRow = StockUniverseRow


class EnvNamespace:
    """仓库路径、venv、工作目录（安装引导）。"""

    @staticmethod
    def repo_root() -> Path:
        from core.infra.setup.core.shared.env import NewTeaQuantSetup

        return NewTeaQuantSetup.repo_root

    @staticmethod
    def venv_python() -> Path:
        from core.infra.setup.core.shared.env import NewTeaQuantSetup

        return NewTeaQuantSetup.venv_python()

    @staticmethod
    def in_virtualenv() -> bool:
        from core.infra.setup.core.shared.env import NewTeaQuantSetup

        return NewTeaQuantSetup.in_virtualenv()

    @staticmethod
    def ensure_sys_path() -> None:
        from core.infra.setup.core.shared.env import NewTeaQuantSetup

        NewTeaQuantSetup.ensure_sys_path()

    @staticmethod
    def to_root_dir() -> None:
        from core.infra.setup.core.shared.env import NewTeaQuantSetup

        NewTeaQuantSetup.to_root_dir()

    @staticmethod
    def ensure_venv(entry_script: str | Path | None = None) -> None:
        from core.infra.setup.core.shared.env import NewTeaQuantSetup

        NewTeaQuantSetup.ensure_venv(entry_script=entry_script)

    @staticmethod
    def ensure_venv_for_setup_step(script_path: str | Path) -> None:
        from core.infra.setup.core.shared.env import NewTeaQuantSetup

        NewTeaQuantSetup.ensure_venv_for_setup_step(script_path)

    @staticmethod
    def requirements_txt() -> Path:
        from core.infra.setup.core.shared.install_runtime import REQUIREMENTS

        return REQUIREMENTS

    @staticmethod
    def ui_bff_requirements() -> Path:
        from core.infra.setup.core.shared.install_runtime import UI_BFF_REQUIREMENTS

        return UI_BFF_REQUIREMENTS

    @staticmethod
    def ui_fed_root() -> Path:
        from core.infra.setup.core.shared.install_runtime import UI_FED_ROOT

        return UI_FED_ROOT


class RuntimeNamespace:
    """安装状态判断与 CLI/UI 安装编排。"""

    @staticmethod
    def needs_install(profile: InstallProfileName) -> bool:
        from core.infra.setup.core.shared.install_runtime import needs_install

        return needs_install(profile)

    @staticmethod
    def cli_install_scope() -> CliInstallScope:
        from core.infra.setup.core.shared.install_runtime import cli_install_scope

        return cli_install_scope()

    @staticmethod
    def install_cli(
        *,
        force: bool = False,
        userspace: str | None = None,
        userspace_conflict: str | None = None,
        db: str | None = None,
        db_host: str | None = None,
        db_port: str | int | None = None,
        db_name: str | None = None,
        db_user: str | None = None,
        db_password: str | None = None,
        db_schema: str | None = None,
        import_demo: bool = True,
        deps_only: bool = False,
    ) -> None:
        from core.infra.setup.core.orchestrator import CliInstallOptions
        from core.infra.setup.core.orchestrator import install_cli_runtime

        install_cli_runtime(
            force=force,
            options=CliInstallOptions(
                userspace=userspace,
                userspace_conflict=userspace_conflict,
                db=db,
                db_host=db_host,
                db_port=None if db_port is None else str(db_port),
                db_name=db_name,
                db_user=db_user,
                db_password=db_password,
                db_schema=db_schema,
                import_demo=import_demo,
                deps_only=deps_only,
            ),
        )

    @staticmethod
    def ensure_cli_install() -> int:
        """通过根目录 ``install.py`` 执行 CLI 安装（user CLI 自动触发）。"""
        from core.infra.setup.core.orchestrator import ensure_cli_install_via_install_py

        return ensure_cli_install_via_install_py()

    @staticmethod
    def bind_install_progress_dir(userspace_root: str | Path) -> Path:
        """将进度目录绑定到目标 userspace（UI 向导 / 外置路径安装）。"""
        from core.infra.setup.core.shared.install_progress import bind_install_progress_dir

        return bind_install_progress_dir(userspace_root)

    @staticmethod
    def read_import_progress() -> dict:
        """给安装页/BFF 的导入进度摘要（与 ``install_progress`` 内部格式一致）。"""
        from core.infra.setup.core.shared.install_progress import read_import_progress

        return read_import_progress()

    @staticmethod
    def clear_import_progress() -> None:
        """清掉导入进度树（残留 running / 重跑前）。"""
        from core.infra.setup.core.shared.install_progress import clear_import_progress

        clear_import_progress()

    @staticmethod
    def reconcile_orphan_import_progress(*, live: bool) -> bool:
        """无活导入任务时清残留 running 进度；``live=True`` 则跳过。"""
        from core.infra.setup.core.shared.install_progress import (
            reconcile_orphan_import_progress,
        )

        return reconcile_orphan_import_progress(live=live)

    @staticmethod
    def set_package_fetcher(fetcher) -> None:
        """注册数据包拉取函数（由 CLI/BFF/install 注入；setup 不依赖官网层）。"""
        from core.infra.setup.core.shared.package_fetch import set_package_fetcher

        set_package_fetcher(fetcher)

    @staticmethod
    def set_data_session_provider(provider) -> None:
        """注册导表会话（由 CLI/BFF/install 注入；setup 不依赖 data_manager）。"""
        from core.infra.setup.core.shared.data_session import set_data_session_provider

        set_data_session_provider(provider)

    @staticmethod
    def member_parts_complete(dest_dir, meta=None) -> bool:
        """会员分卷是否已齐套（跨模块请用本方法，勿深导入 ``data_packages``）。"""
        from core.infra.setup.core.steps.import_data.data_packages import (
            member_parts_complete as _complete,
        )

        return _complete(dest_dir, meta)

    @staticmethod
    def import_data_pack(
        *,
        pack_kind: str = "demo",
        force: bool = False,
        remove_extract: bool = True,
    ) -> int:
        """导入演示/会员等数据包（``SetupDataInstaller``）；成功返回 ``0``。

        缺本地包时调用已注入的 fetcher（或 ``NTQ_SETUP_PACKAGE_FETCHER``）。
        """
        from core.infra.setup.core.shared.data_session import get_data_session_provider
        from core.infra.setup.core.shared.package_fetch import get_package_fetcher
        from core.infra.setup.core.steps.import_data.installer import SetupDataInstaller

        get_package_fetcher()  # 触发环境变量懒加载
        get_data_session_provider()
        kind = str(pack_kind or "demo").strip().lower() or "demo"
        SetupDataInstaller(pack_kind=kind, table_prefix="").run(
            force=force,
            remove_extract=remove_extract,
        )
        return 0

    @staticmethod
    def install_ui(*, force: bool = False) -> None:
        from core.infra.setup.core.orchestrator import install_ui_runtime

        install_ui_runtime(force=force)

    @staticmethod
    def check_ui_prerequisites() -> tuple[bool, str]:
        from core.infra.setup.core.orchestrator import check_runtime_prerequisites

        return check_runtime_prerequisites()

    @staticmethod
    def launch_ui() -> None:
        from core.infra.setup.core.orchestrator import launch_ui_stack

        launch_ui_stack()

    @staticmethod
    def set_ui_dev_mode(enabled: bool) -> None:
        from core.infra.setup.core.shared.install_runtime import set_ui_dev_mode

        set_ui_dev_mode(enabled)

    @staticmethod
    def fed_build_ready() -> bool:
        from core.infra.setup.core.shared.install_runtime import fed_build_ready

        return fed_build_ready()

    @staticmethod
    def userspace_ready() -> bool:
        from core.infra.setup.core.shared.install_runtime import userspace_ready

        return userspace_ready()

    @staticmethod
    def pipeline_ready() -> bool:
        from core.infra.setup.core.shared.setup_session import is_ready

        return is_ready()

    @staticmethod
    def mark_cli_ready() -> None:
        from core.infra.setup.core.shared.install_runtime import mark_cli_success_fingerprint

        mark_cli_success_fingerprint()

    @staticmethod
    def mark(
        profile: InstallProfileName,
        *,
        success: bool,
        failed_step_id: str = "",
        fingerprints: Optional[Dict[str, Any]] = None,
    ) -> None:
        from core.infra.setup.core.shared.install_runtime import mark_runtime

        mark_runtime(
            profile,
            success=success,
            failed_step_id=failed_step_id,
            fingerprints=fingerprints,
        )

    # --- UI wizard / BFF session（勿深导入 setup_session / install_progress）---

    @staticmethod
    def session_state_path() -> Path:
        from core.infra.setup.core.shared.setup_session import STATE_FILE

        return Path(STATE_FILE)

    @staticmethod
    def new_session_state(definition: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        from core.infra.setup.core.shared.setup_session import new_state

        return new_state(definition)

    @staticmethod
    def load_session_state(
        definition: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        from core.infra.setup.core.shared.setup_session import load_state

        return load_state(definition)

    @staticmethod
    def save_session_state(state: Dict[str, Any]) -> None:
        from core.infra.setup.core.shared.setup_session import save_state

        save_state(state)

    @staticmethod
    def wants_skip_input(inputs: Optional[Dict[str, Any]]) -> bool:
        from core.infra.setup.core.shared.pipeline_state import wants_skip_input

        return wants_skip_input(inputs)

    @staticmethod
    def failure_message(raw: str) -> str:
        from core.infra.setup.core.shared.step_errors import setup_failure_message

        return str(setup_failure_message(raw) or "")

    @staticmethod
    def write_database_install_config(userspace_root: str | Path, inputs: Dict[str, Any]) -> None:
        from core.infra.setup.core.steps.db_connection.db_install_config import (
            write_database_install_config,
        )

        write_database_install_config(userspace_root, inputs or {})

    @staticmethod
    def build_import_plan() -> Dict[str, Any]:
        from core.infra.setup.core.steps.import_data.import_plan import build_import_plan

        return build_import_plan()

    @staticmethod
    def describe_data_packages() -> Dict[str, Any]:
        from core.infra.setup.core.steps.import_data.data_packages import describe_data_packages

        return describe_data_packages()

    @staticmethod
    def open_install(step_ids, *, done_ids=()) -> None:
        from core.infra.setup.core.shared.install_progress import open_install

        open_install(step_ids, done_ids=done_ids)

    @staticmethod
    def begin_install_step(step_id: str) -> None:
        from core.infra.setup.core.shared.install_progress import begin_install_step

        begin_install_step(step_id)

    @staticmethod
    def finish_install_step(step_id: str) -> None:
        from core.infra.setup.core.shared.install_progress import finish_install_step

        finish_install_step(step_id)

    @staticmethod
    def pause_install_step(step_id: str) -> None:
        from core.infra.setup.core.shared.install_progress import pause_install_step

        pause_install_step(step_id)

    @staticmethod
    def close_install() -> None:
        from core.infra.setup.core.shared.install_progress import close_install

        close_install()

    @staticmethod
    def fail_install(step_id: str, detail: str = "") -> None:
        from core.infra.setup.core.shared.install_progress import fail_install

        fail_install(step_id, detail)


class ArtifactsNamespace:
    """安装产物工厂（userspace zip / 演示数据包 / 抽样股票池）。"""

    @staticmethod
    def package_userspace(*, write_zip: bool = True) -> int:
        from core.infra.setup.core.steps.init_userspace import package_init_userspace

        return package_init_userspace(write_zip=write_zip)

    @staticmethod
    def export_demo_data(argv: Optional[Sequence[str]] = None) -> int:
        from core.infra.setup.core.shared.data_session import get_data_session_provider
        from core.infra.setup.core.steps.import_data.export.demo_data_exporter import main

        get_data_session_provider()  # 触发环境变量懒加载
        return main(list(argv) if argv is not None else None)

    @staticmethod
    def clear_static_data_packages() -> int:
        from core.infra.setup.core.steps.import_data.data_packages import (
            clear_static_data_packages,
        )

        return clear_static_data_packages()

    @staticmethod
    def load_stock_universe(dm: Any) -> List[StockUniverseRow]:
        from core.infra.setup.core.steps.import_data.export.stock_pool import (
            load_stock_universe,
        )

        return load_stock_universe(dm)

    @staticmethod
    def sample_stratified_stock_pool(
        universe: Sequence[StockUniverseRow],
        *,
        target_n: int,
        seed: int,
        min_per_stratum: int = MIN_PER_STRATUM,
    ) -> tuple[List[str], SamplingReport]:
        from core.infra.setup.core.steps.import_data.export.stock_pool import (
            sample_stratified_stock_pool,
        )

        return sample_stratified_stock_pool(
            universe,
            target_n=target_n,
            seed=seed,
            min_per_stratum=min_per_stratum,
        )

    @staticmethod
    def log_sampling_report(
        report: SamplingReport,
        *,
        status_labels: Optional[Dict[str, str]] = None,
    ) -> None:
        from core.infra.setup.core.steps.import_data.export.stock_pool import (
            log_sampling_report,
        )

        log_sampling_report(
            report,
            status_labels=status_labels if status_labels is not None else LIST_STATUS_LABELS,
        )


class MetaNamespace:
    """安装步骤元数据（UI wizard / CLI 步骤序）。"""

    @staticmethod
    def load_step_meta(*, ui_only: bool = True) -> List[Dict[str, Any]]:
        from core.infra.setup.core.shared.meta_loader import load_setup_step_meta

        return load_setup_step_meta(ui_only=ui_only)


class TraceNamespace:
    """安装 / 启动埋点（失败不影响安装结果）。"""

    @staticmethod
    def install_complete(
        *,
        success: bool,
        entry: InstallEntry,
        error_code: Optional[str] = None,
        elapsed_seconds: Optional[float] = None,
        step_seconds: Optional[dict] = None,
        skipped: Optional[list] = None,
    ) -> None:
        from core.infra.setup.core.shared.trace_events import SetupTrace

        SetupTrace.install_complete(
            success=success,
            entry=entry,
            error_code=error_code,
            elapsed_seconds=elapsed_seconds,
            step_seconds=step_seconds,
            skipped=skipped,
        )

    @staticmethod
    def install_step_failed(
        *,
        step: str,
        entry: InstallEntry,
        message: str = "",
        exc: Optional[BaseException] = None,
        extra: Optional[dict] = None,
    ) -> None:
        from core.infra.setup.core.shared.trace_events import SetupTrace

        SetupTrace.install_step_failed(
            step=step,
            entry=entry,
            message=message,
            exc=exc,
            extra=extra,
        )

    @staticmethod
    def app_start(*, entry: AppEntry, command: Optional[str] = None) -> None:
        from core.infra.setup.core.shared.trace_events import SetupTrace

        SetupTrace.app_start(entry=entry, command=command)

    @staticmethod
    def ensure_install_id() -> None:
        from core.infra.setup.core.shared.trace_events import SetupTrace

        SetupTrace.ensure_install_id()


class LicenseNamespace:
    """使用条款同意（``.ntq/license_acceptance.json``）。"""

    @staticmethod
    def is_accepted() -> bool:
        from core.infra.setup.core.shared.license_acceptance import is_accepted

        return is_accepted()

    @staticmethod
    def ensure_accepted(*, source: str, assume_accepted: bool = False) -> bool:
        from core.infra.setup.core.shared.license_acceptance import ensure_accepted

        return ensure_accepted(source=source, assume_accepted=assume_accepted)

    @staticmethod
    def entry_path() -> str:
        from core.infra.setup.core.shared.license_acceptance import entry_path

        return entry_path()

    @staticmethod
    def apply_trace_consent() -> None:
        from core.infra.setup.core.shared.license_acceptance import apply_trace_consent

        apply_trace_consent()

    @staticmethod
    def status_payload() -> dict:
        from core.infra.setup.core.shared.license_acceptance import status_payload

        return status_payload()

    @staticmethod
    def accept(*, source: str) -> None:
        from core.infra.setup.core.shared.license_acceptance import accept

        accept(source=source)

    @staticmethod
    def exit_process_soon() -> None:
        from core.infra.setup.core.shared.license_acceptance import exit_process_soon

        exit_process_soon()


class Setup:
    """安装域门面（Facade）。静态 API，勿实例化。"""

    env = EnvNamespace
    runtime = RuntimeNamespace
    artifacts = ArtifactsNamespace
    meta = MetaNamespace
    trace = TraceNamespace
    license = LicenseNamespace
    types = TypesNamespace
