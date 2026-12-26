# Trace API 文档

**模块：** `infra.trace` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

> 须与 `module_info.yaml` 一致。  
> 本文档是本模块公开调用面的**唯一人读 API 文档**。  
> core 仍为 `0.x`：公开入口状态最高 **`beta`**（禁止 `stable`）。  
> 所列门面入口须有 `__test__/test_api.py` 覆盖。

快速开始见 [QUICKSTART.md](./QUICKSTART.md)。术语见 [glossary.yaml](./glossary.yaml)。架构见 [ARCHITECTURE.md](./docs/ARCHITECTURE.md)。

**公开约定：** 包根仅导出 `Trace`；类型从 [`contracts.py`](./contracts.py) 导入，或经 `Trace.types`。内置默认见 [`core/defaults.py`](./core/defaults.py)。

---

## Trace

**描述：** 匿名 usage 上报门面（opt-in；静态 API，勿实例化）

#### ask_permission

`Trace.ask_permission(*, source: str = "cli") -> bool`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 已有决定则 no-op；TTY 询问；非 TTY 不写文件。返回是否已授权

#### track

`Trace.track(event: str, body: Mapping | None = None) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 构造事件后立刻 POST；失败则写入本地 queue 待重试

#### track_setup

`Trace.track_setup(event: str, body: Mapping | None = None) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 安装流水线事件（`install.complete` / `install.step_failed`）

#### track_member_bind

`Trace.track_member_bind(*, source: str = "", force: bool = False) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.3`
- **描述：** 已装载会员凭证时上报 `member.bind`（带 Bearer），把本机 `installation_id` 绑到官网 uid。不依赖使用统计同意；`force=True` 总是发送（凭证保存后），否则按本地 marker 去重

#### queue

`Trace.queue(event: str, body: Mapping | None = None) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 仅写入本地队列（无网络 I/O）

#### send

`Trace.send(*, budget: str | SendBudget | None = None) -> int`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 按预算发送队列；返回成功条数

#### start_background_drain

`Trace.start_background_drain() -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** BFF/长进程后台 drain（幂等）

#### register_endpoint

`Trace.register_endpoint(url: str, *, setup_without_consent: bool = False) -> None`

- **类型：** `static`
- **状态：** `beta`
- **引入版本：** `0.1.4`
- **描述：** 登记发送端 URL。由入口 / `ntq_external` 调用；trace 不内置官网地址。`setup_without_consent=True` 时安装类事件可不经使用统计同意

### config

`Trace.config.is_enabled() -> bool`  
`Trace.config.load() -> dict`

- **状态：** `beta`
- **描述：** 只读配置（含解析后的 `target_url`）

### consent

| API | 作用 |
|-----|------|
| `needs_ask()` | 尚无 decision → `True`（UI 弹窗判断） |
| `is_decided()` / `is_granted()` | 是否已有决定 / 是否同意 |
| `grant` / `revoke` / `set` | 写入决定；`revoke` 清空本地队列 |
| `read()` | `{decided, enabled, decided_at, source}` |

- **状态：** `beta`

### types

**描述：** `SendBudget` / `TraceConfig` / `TraceConsent` / `TraceEvent` / `TraceDefaults`

---

## 配置与目标 URL

| 来源 | 优先级 | 说明 |
|------|--------|------|
| `NTQ_TRACE_ENDPOINT` / `NTQ_TRACE_TIMEOUT` | 最高 | 环境变量覆盖 |
| `userspace/system/config/trace.json` | 中 | 可选 tunables（`target_url` 等）；**不含**同意开关 |
| [`core/defaults.py`](./core/defaults.py) `TraceDefaults` | 最低 | **改内置默认地址改这里** |

同意：`userspace/system/config/prefs/trace_consent.json`；另有 `NTQ_TRACE_SKIP` / `NTQ_TRACE_ENABLED`。

`trace.json` 示例：

```json
{
  "target_url": "https://staging.example/api/v1/traces",
  "timeout_sec": 3.0
}
```

---

## contracts

| 符号 | 说明 |
|------|------|
| `SendBudget` | `standard` / `extreme` / `auto` |
| `TraceConsent` / `TraceConfig` / `TraceEvent` | 同意、配置、事件 schema |
