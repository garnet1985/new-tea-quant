# Setup API 文档

**模块：** `infra.setup` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

> 须与 `module_info.yaml` 的 `version` / `compatible_core_versions` 一致。  
> 本文档是本模块公开调用面的**唯一人读 API 文档**。  
> core 仍为 `0.x`：公开入口状态最高 **`beta`**（禁止 `stable`）。  
> 所列门面入口须有 `__test__/test_api.py` 覆盖。

快速开始见 [QUICKSTART.md](./QUICKSTART.md)。术语见 [glossary.yaml](./glossary.yaml)。架构见 [ARCHITECTURE.md](./docs/ARCHITECTURE.md)。

**公开约定：** 包根仅导出 `Setup`；类型从 [`contracts.py`](./contracts.py) 导入，或经 `Setup.types`。  
**边界：** 安装逻辑只在 `setup/`；`cli.py` / `devcli.py` / `install.py` / `launcher.py` / BFF 只调用本门面。

---

## Setup

**描述：** 安装域门面类（Facade）— 下挂 `env` / `runtime` / `artifacts` / `meta` / `trace` / `license` / `types`

### env

**描述：** 仓库路径、venv、工作目录

#### repo_root

`Setup.env.repo_root() -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 仓库根目录

#### venv_python / in_virtualenv

`Setup.env.venv_python() -> Path`  
`Setup.env.in_virtualenv() -> bool`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`

#### ensure_sys_path / to_root_dir

`Setup.env.ensure_sys_path() -> None`  
`Setup.env.to_root_dir() -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 将仓库根加入 `sys.path`；`chdir` 到仓库根

#### ensure_venv

`Setup.env.ensure_venv(entry_script: str | Path | None = None) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 不在 venv 中则创建 `venv/` 并用其解释器 `exec` 当前入口脚本。项目 venv 低于 `core.system` 最低 Python 版本时退出

#### ensure_venv_for_setup_step

`Setup.env.ensure_venv_for_setup_step(script_path: str | Path) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** `core/infra/setup/core/steps/*/install.py` 直接执行时切到项目 venv。版本过低时同样退出

#### requirements_txt / ui_bff_requirements / ui_fed_root

`Setup.env.requirements_txt() -> Path`  
`Setup.env.ui_bff_requirements() -> Path`  
`Setup.env.ui_fed_root() -> Path`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`

---

### runtime

**描述：** 安装状态与 CLI / UI 安装编排

#### needs_install

`Setup.runtime.needs_install(profile: "cli" | "ui") -> bool`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 状态文件、core 版本、userspace、runtime 成功标记、依赖指纹；并确认当前解释器能导入关键包（UI: flask，CLI: pandas）。venv 重建后即使旧 `install-state.json` 仍记成功，也会重新安装。

#### cli_install_scope

`Setup.runtime.cli_install_scope() -> "full" | "deps_only" | "none"`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`

#### install_cli / ensure_cli_install

`Setup.runtime.install_cli(*, force: bool = False, userspace=None, userspace_conflict=None, db=None, db_host=None, db_port=None, db_name=None, db_user=None, db_password=None, db_schema=None, import_demo: bool = True, deps_only: bool = False) -> None`  
`Setup.runtime.ensure_cli_install() -> int`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`（`userspace` / `db` 参数：`0.1.1`）
- **描述：** 跑 CLI 安装步骤，不询问 userspace / 数据库。使用条款在 `install.py` 与 `cli.py` 入口询问，不在本方法内。省略 userspace/db 走默认（`<repo>/userspace` + DuckDB）；传入则必须按参数执行，失败即停。默认从官网下载并导入演示包（覆盖同名表）；`import_demo=False`（`install.py --skip-demo-data`）跳过。`deps_only=True` 只跑系统检查和依赖安装。根目录 `python install.py` 显式执行（已就绪也再跑）。`ensure_cli_install` 经 `install.py --if-needed`（user CLI 自动触发）：依赖指纹变化时只更新依赖；完整安装默认仍导入演示包。跳过演示数据时结束提示 `python cli.py id`。完成后写入 `.ntq/setup-runtime.json`（`isReady`），与 UI 向导同一份状态。

#### bind_install_progress_dir / read_import_progress

`Setup.runtime.bind_install_progress_dir(userspace_root: str | Path) -> Path`  
`Setup.runtime.read_import_progress() -> dict`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.1`
- **描述：** UI 向导把进度目录绑到外置 userspace；安装页轮询导入阶段的 phase/ratio/表计数。内部仍用 `install_progress`，外部勿 deep-import

#### set_package_fetcher

`Setup.runtime.set_package_fetcher(fetcher) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.1`
- **描述：** 注册数据包拉取回调（或由环境变量 `NTQ_SETUP_PACKAGE_FETCHER=module:callable` 懒加载）。缺本地包时调用；无 fetcher 则报错。官网实现由入口注入，setup **不**依赖 `ntq_external`

#### set_data_session_provider

`Setup.runtime.set_data_session_provider(provider) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.1`
- **描述：** 注册导表会话（需实现 `open(*, is_verbose=False)` / `reset()`；或由环境变量 `NTQ_SETUP_DATA_SESSION=module:attr` 懒加载）。导入/导出缺 provider 则报错。实现由入口注入，setup **不**依赖 `data_manager`

#### import_data_pack

`Setup.runtime.import_data_pack(*, pack_kind="demo", force=False, remove_extract=True) -> int`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.4.4`（`import_data_pack`：同轨扩展）
- **描述：** 导入演示/会员等数据包（`SetupDataInstaller`）。目录为 `userspace/system/.ntq/packages/{demo|member|…}/`；无 zip 时走已注入 fetcher；`force` 重新拉取并全量重导；BFF / CLI 只留壳，勿 deep-import installer

#### install_ui / check_ui_prerequisites / launch_ui / set_ui_dev_mode

`Setup.runtime.install_ui(*, force: bool = False) -> None`  
`Setup.runtime.check_ui_prerequisites() -> tuple[bool, str]`  
`Setup.runtime.launch_ui() -> None`  
`Setup.runtime.set_ui_dev_mode(enabled: bool) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`

#### fed_build_ready / userspace_ready / pipeline_ready / mark_cli_ready / mark

`Setup.runtime.fed_build_ready() -> bool`  
`Setup.runtime.userspace_ready() -> bool`  
`Setup.runtime.pipeline_ready() -> bool`  
`Setup.runtime.mark_cli_ready() -> None`  
`Setup.runtime.mark(profile, *, success: bool, failed_step_id="", fingerprints=None) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`（`pipeline_ready` / `mark_cli_ready`：`0.1.1`）
- **描述：** `pipeline_ready` 读取 `.ntq/setup-runtime.json` 的 `isReady`（CLI 与 UI 向导共用）。UI 向导完成后调用 `mark_cli_ready` 写入 CLI 指纹，避免两边状态分叉。

#### session / wizard helpers（BFF）

`Setup.runtime.session_state_path() -> Path`  
`Setup.runtime.new_session_state(definition=None) -> dict`  
`Setup.runtime.load_session_state(definition=None) -> dict`  
`Setup.runtime.save_session_state(state) -> None`  
`Setup.runtime.wants_skip_input(inputs) -> bool`  
`Setup.runtime.failure_message(raw) -> str`  
`Setup.runtime.write_database_install_config(userspace_root, inputs) -> None`  
`Setup.runtime.build_import_plan() -> dict`  
`Setup.runtime.describe_data_packages() -> dict`  
`Setup.runtime.open_install` / `begin_install_step` / `finish_install_step` / `pause_install_step` / `close_install` / `fail_install`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.1`（本分支扩展，不升号）
- **描述：** UI 向导会话与安装进度树；BFF 只经门面，勿深导入 `setup_session` / `install_progress` / `import_plan`

---

### artifacts

**描述：** 安装产物工厂（userspace zip；数据包导出到 `userspace/system/.ntq/packages/{demo|member|full}/`）

#### package_userspace

`Setup.artifacts.package_userspace(*, write_zip: bool = True) -> int`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 同步仓库 `userspace/` → `core/infra/setup/core/steps/init_userspace/assets/` 并可选写 zip；`0` 成功

#### export_demo_data

`Setup.artifacts.export_demo_data(argv: Sequence[str] | None = None) -> int`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 导出安装/会员数据包到 `userspace/system/.ntq/packages/{demo|member|full}/`；`argv` 同 `python -m core.infra.setup.core.steps.import_data.export`（需 `--demo` / `--member` / `--full`；无参数只打印帮助；前导 `--` 会在内部去掉）

#### clear_static_data_packages

`Setup.artifacts.clear_static_data_packages() -> int`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.1`
- **描述：** 删除 `userspace/system/.ntq/packages/{demo,member,full}`；返回清理的目录数

#### load_stock_universe / sample_stratified_stock_pool / log_sampling_report

`Setup.artifacts.load_stock_universe(dm) -> list[StockUniverseRow]`  
`Setup.artifacts.sample_stratified_stock_pool(universe, *, target_n, seed, min_per_stratum=MIN_PER_STRATUM) -> tuple[list[str], SamplingReport]`  
`Setup.artifacts.log_sampling_report(report, *, status_labels=None) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.1`
- **描述：** 演示导出与 cli `sample_stock_list` 共用的分层抽样；类型与默认常量见 `contracts` / `Setup.types`

---

### meta

#### load_step_meta

`Setup.meta.load_step_meta(*, ui_only: bool = True) -> list[dict]`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 读取 `core/infra/setup/core/steps/*/meta.json`，按依赖拓扑排序

---

### trace

`Setup.trace.install_complete(*, success: bool, entry: "ui" | "cli", error_code=None, elapsed_seconds=None, step_seconds=None, skipped=None) -> None`  
`Setup.trace.install_step_failed(*, step: str, entry: "ui" | "cli", message="", exc=None, extra=None) -> None`  
`Setup.trace.app_start(*, entry: "ui" | "cli" | "devcli", command: str | None = None) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 失败不影响安装。`install_complete` 可带 `elapsed_seconds` 与各步 `step_seconds`（如 `resolve_deps` / `resolve_ml_deps`）。`install_step_failed` 带稳定 `error_class`（含 `db_auth` / `db_connect` / `db_config`）与脱敏 `message_safe`（去掉 traceback 栈帧，保留末尾异常行）。CLI 侧 `app_start` 仅对策略/Tag 的 run 类命令上报，并可带 `command`（如 `cli.py sp --strategy …`）

---

### license

**描述：** 使用条款同意（``.ntq/license_acceptance.json``，修订号变化须重问）

#### is_accepted / ensure_accepted / entry_path / apply_trace_consent / status_payload / accept / exit_process_soon

`Setup.license.is_accepted() -> bool`  
`Setup.license.ensure_accepted(*, source: str, assume_accepted: bool = False) -> bool`  
`Setup.license.entry_path() -> str`  
`Setup.license.apply_trace_consent() -> None`  
`Setup.license.status_payload() -> dict`  
`Setup.license.accept(*, source: str) -> None`  
`Setup.license.exit_process_soon() -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** `install.py` / `cli.py` / `launcher.py` / BFF 入口使用；同意后可选同步 trace 采集偏好。官网 URL 由 BFF 合并进 `status_payload`，setup 不依赖 `ntq_external`。

#### ensure_install_id（trace）

`Setup.trace.ensure_install_id() -> None` — UI 向导开跑 / init_userspace 后确保安装 trace id。

---

### types

与 [`contracts.py`](./contracts.py) 同源：`InstallProfileName`、`CliInstallScope`、`InstallEntry`、`AppEntry`。
