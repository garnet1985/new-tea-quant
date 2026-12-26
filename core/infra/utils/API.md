# Utils API 文档

**模块：** `infra.utils` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

> 须与 `module_info.yaml` 一致。  
> 本文档是本模块公开调用面的**唯一人读 API 文档**。  
> core 仍为 `0.x`：公开入口状态最高 **`beta`**（禁止 `stable`）。  
> 所列门面入口须有 `__test__/test_api.py` 覆盖。

快速开始见 [QUICKSTART.md](./QUICKSTART.md)。术语见 [glossary.yaml](./glossary.yaml)。架构见 [ARCHITECTURE.md](./docs/ARCHITECTURE.md)。

**公开约定：** 包根仅导出 `Utils`；周期常量可从 [`contracts.py`](./contracts.py) 导入。实现位于 `core/`，禁止 deep-import。

---

## Utils

**描述：** 通用无业务工具门面 — `date` / `types` / `io` / `math` / `markdown` / `locale` / `pkg` / `net` / `process` / `source`

### source

`Utils.source` 绑定 `SourceText`。用户扩展落盘共用：`syntax_error`、`syntax_error_file`、`unique`、`valid_folder_key`、`coerce_json_literals`、`python_literal`、`dict_after`、`scrub_path`、`write_settings_meta_key`、`resolve_child`。

### date

`Utils.date` 绑定内部 `DateUtils` 类（全部 `@staticmethod`）。

常用：

| 方法 | 说明 |
|------|------|
| `today()` | 今日 `YYYYMMDD` |
| `normalize_str` / `normalize` / `to_format` | 解析与格式化 |
| `add_days` / `sub_days` / `diff_days` | 日级运算 |
| `is_before` / `is_after` / `is_same` | 比较 |
| `to_period_str` / `from_period_str` / `add_periods` … | 周期运算 |
| `get_query_date_range_min` / `QUERY_DATE_RANGE_MAX` | 无界查询日期范围 |
| `PERIOD_DAY` / `PERIOD_MONTH` / … | 周期常量 |

> 业务默认开始日请用 `ProjectContext.config.get_default_start_date()`，不在本门面提供。

- **状态：** `beta`
- **举例：**

```python
from core.infra.utils import Utils

Utils.date.normalize_str("2024-01-15")  # "20240115"
Utils.date.diff_days("20240101", "20240116")
```

### types

`Utils.types` 绑定内部 `TypeUtils`：类型判断、`deep_merge` / `deep_diff`、DataFrame 薄封装。

- **状态：** `beta`

### io

| 方法 | 说明 |
|------|------|
| `write_dicts_to_csv` / `read_csv_to_dicts` | List[dict] ↔ CSV |
| `dicts_to_csv_bytes` / `csv_bytes_to_dicts` | 内存 CSV |
| `write_archive` / `read_archive_files` | zip / tar.gz / csv |
| `atomic_write_bytes` / `atomic_write_json` | 同目录临时文件 + replace |

- **状态：** `beta`
- **引入版本（原子写）：** `0.2.3`

### math

`Utils.math.deterministic_unit_float(*key_parts) -> float`

- **状态：** `beta`
- **描述：** SHA-256 派生的确定性 `[0,1)` 伪随机

### markdown

`Utils.markdown` 绑定 `MarkdownMgr`：MD 模版 ``{{:token}}`` 填充。

| 方法 | 说明 |
|------|------|
| `load_template(path)` | 从文件加载模版，扫描 token |
| `from_text(text)` | 从字符串加载模版 |
| `fill(token, content)` / `fill_many({...})` | 填值（同名后写覆盖；非 str → `""`） |
| `save(path)` / `render()` | 未填 token 报错；写出 MD |
| `clear()` | 清空已填值 |

- **状态：** `beta`
- **举例：**

```python
from core.infra.utils import Utils

mgr = Utils.markdown.load_template("REPORT_TEMPLATE.md")
mgr.fill("wall_clock_seconds", "3s")
mgr.save("out/REPORT.md")
```

### locale

`Utils.locale.is_china() -> bool`（同 `Utils.is_china()`）

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.1`
- **描述：** 本机是否在中国大陆。只认大陆时区地名（`Asia/Shanghai` 等）或 `zh_CN`，**不用** UTC+8（Perth / Singapore 为假）。不含网络探测。
- **举例：**

```python
from core.infra.utils import Utils

if Utils.locale.is_china():
    ...
# 或 Utils.is_china()
```

### pkg

`Utils.pkg.use_china_mirror() -> bool`  
`Utils.pkg.pip_args() -> list[str]`  
`Utils.pkg.run_pip(pip_argv, *, cwd=None, env=None, python=None) -> int`  
`Utils.pkg.npm_env(base: Mapping[str, str] | None = None) -> dict`  
`Utils.pkg.announce() -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.2`
- **描述：** pip 与 npm 拉外部依赖的唯一网络策略。优先级：`USE_CHINA_MIRROR=1/0` → `Utils.is_china()` → pypi.org 两秒探不通则镜像。国内：pip 默认中科大（`run_pip` 失败会换清华 / 阿里云 / 官方）、npm npmmirror。`pip_args` 含超时；`npm_env` 写入 `npm_config_registry` 与 fetch 超时。
- **举例：**

```python
from core.infra.utils import Utils

Utils.pkg.announce()
code = Utils.pkg.run_pip(["install", "-r", "requirements.txt"])
npm_env = Utils.pkg.npm_env()
```

### net

`Utils.net.https_context() -> ssl.SSLContext`  
`Utils.net.urlopen_https(req, *, timeout=None, **kwargs)`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.3`
- **描述：** HTTPS 优先用 certifi CA（规避 macOS 官方 Python 缺系统证书）。调用方经门面使用，勿深导入 `core/net/ssl_context`
- **举例：**

```python
from core.infra.utils import Utils
from urllib.request import Request

with Utils.net.urlopen_https(Request("https://example.com"), timeout=10) as resp:
    ...
```

### process

`Utils.process.interrupt_requested() -> bool`  
`Utils.process.request_interrupt() -> None`  
`Utils.process.kill_process_group(pid, *, grace_sec=5.0) -> None`  
`Utils.process.terminate_multiprocessing_children(*, grace_sec=3.0) -> None`  
`Utils.process.kill_pids_with_process_groups(pids, *, grace_sec=5.0) -> int`  
`Utils.process.pids_listening_on(port) -> list[int]`  
`Utils.process.process_cmdline(pid) -> str`  
`Utils.process.windows_new_process_group_flag() -> int`  
`Utils.process.install_interrupt_force_exit() -> None`  
`Utils.process.interrupt_force_exit_installed() -> bool`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.2.3`（本分支从 `core.ui` 迁入，不升号）
- **描述：** 进程组 / Ctrl+C / 监听端口；launcher、BFF、DuckDB、BE 共用

---

## contracts

| 符号 | 说明 |
|------|------|
| `PERIOD_DAY` … `PERIOD_YEAR` | 周期类型字符串常量 |
| `PeriodType` / `ArchiveFormat` | Literal 别名 |
