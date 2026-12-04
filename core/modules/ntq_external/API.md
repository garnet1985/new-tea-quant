# NtqExternal API 文档

**模块：** `modules.ntq_external` · **版本：** `0.6.0`

**最低支持核心版本：** `0.6.0`

> 须与 `module_info.yaml` 一致。core 仍为 `0.x`：公开入口状态最高 **`beta`**（禁止 `stable`）。

架构见 [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)。术语见 [glossary.yaml](./glossary.yaml)。

**公开约定：** 包根导出 `register_trace_endpoint`、`site_urls`、`is_enabled` / `MODULE_NAME`。  
本模块为 **`package: custom`**（可关，默认启用）；调用方应先 `is_enabled()`（或 `ModuleManager.is_enabled`），未启用时软降级。会员资料、反馈为**模块间入口**，由 `data_source`、UI/BFF 直接使用子包。

## is_enabled

`is_enabled() -> bool`（亦见 `gate.is_enabled`）

- **状态：** `beta`
- **描述：** 官网层是否启用；跟 Module Manager 清单

---

## site_urls

`site_urls() -> dict`

- **类型：** 模块级函数
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 返回官网页面地址。调用方拿不到本模块时，应视为没有官网入口
- **参数：** 无
- **返回值：** `dict`，固定键：

| 键 | 类型 | 说明 |
|----|------|------|
| `disclaimer_url` | `str` | 免责声明 |
| `license_url` | `str` | 许可协议 |
| `contact_url` | `str` | 联系我们 |
| `docs_url` | `str` | 文档首页 |
| `register_url` | `str` | 注册 / 登录 |
| `docs` | `dict` | 文档页：`strategy` / `opportunities` / `tag` / `datasource` / `contract` |

- **举例：**

```python
from core.modules.ntq_external import site_urls

urls = site_urls()
print(urls["register_url"])
```

## register_trace_endpoint

`register_trace_endpoint() -> None`

- **类型：** 模块级函数
- **状态：** `beta`
- **引入版本：** `0.1.0`
- **描述：** 把官网 trace 地址登记到 `infra.trace`。**模块导入时已自动调用一次**；安装事件不受使用统计开关约束
- **参数：** 无
- **返回值：** `None`
- **错误与异常：** 不抛业务异常；登记失败由 `infra.trace` 自行处理

---

## 模块间入口

以下入口不经包根导出，供已有调用方使用。字段变更须同步本表与 `__test__/TEST_CASES.md`。

### Feedback

`from core.modules.ntq_external.feedback import Feedback`

静态门面，所有方法不抛异常、失败不影响调用方。

| 方法 | 签名 | 说明 |
|------|------|------|
| `submit` | `(*, rating, text="", source="popup", meta=None) -> bool` | 提交一条反馈；返回 HTTP 是否受理 |
| `note_task_success` | `(*, source="") -> dict` | 记录一次任务成功，可能返回 `should_prompt=True` |
| `snooze_prompt` | `() -> bool` | 本次稍后再提示 |
| `disable_prompts` | `(*, source="popup") -> bool` | 不再提示（可在设置中重新开启） |
| `get_prefs` | `() -> dict` | 读取本地提示偏好 |
| `set_prompts_disabled` | `(disabled, *, source="settings_ui") -> bool` | 设置是否禁用提示 |
| `contact_url` | `() -> str` | 联系我们页面地址 |

### install_demo

`from core.modules.ntq_external.install_demo import download_install_demo, resolve_install_demo_url`

公开演示安装包（无需会员凭证）。供 `infra.setup` 在本地无 zip 时拉取。

| 符号 | 签名 | 说明 |
|------|------|------|
| `resolve_install_demo_url` | `() -> str` | 下载 URL；可用 `NTQ_INSTALL_DEMO_URL` 覆盖 |
| `resolve_install_demo_meta_url` | `() -> str` | meta URL；可用 `NTQ_INSTALL_DEMO_META_URL` 覆盖 |
| `fetch_install_demo_meta` | `(*, timeout_sec=30.0) -> dict` | 拉取 meta JSON |
| `download_install_demo` | `(dest_dir, *, force=False, timeout_sec=120.0) -> Path` | 写入 `dest_dir/data_demo.zip`；已存在且非 force 则跳过；有 meta 时校验 sha256 |

失败抛 `InstallDemoError`。

### member_profile

`from core.modules.ntq_external.member_profile import member_profile`

`member_profile() -> dict`

已登录时返回会员资料；否则返回访客态。**响应中不含凭证。**

| 字段 | 类型 | 说明 |
|------|------|------|
| `signed_in` | `bool` | 是否已登录 |
| `reason` | `str \| None` | 访客原因：`missing` / `rejected` / `unreachable`；已登录时为 `None` |
| `name` / `avatar` | `str \| None` | 昵称、头像 URL |
| `points` | `int \| None` | 点数；访客为 `None` |
| `tier` | `str \| None` | `standard` / `pro`；访客为 `None` |
| `is_pro` | `bool` | 是否 Pro |
| `catfood` | `float \| None` | 猫粮余额 |
| `token_balance` | `int \| None` | token 余额 |
| `currency` | `str \| None` | 币种 |
| `sync_access` | `str \| None` | 数据同步范围：`demo` / `all`；访客为 `None` |
| `register_url` | `str` | 注册地址 |

- **举例：**

```python
from core.modules.ntq_external.member_profile import member_profile

profile = member_profile()
if profile["signed_in"]:
    print(profile["name"], profile["tier"])
```

---

### member_channel（AI）

`from core.modules.ntq_external.ai import member_channel`  
或 `from core.modules.ntq_external.ai.member_channel import complete, fetch_member_quota, fetch_member_usage`

| 符号 | 签名 | 说明 |
|------|------|------|
| `complete` | `(messages, *, max_tokens=2048, temperature=0.2, ...) -> CompleteResult` | 官网会员补全；经 `infra.ai.AiChannel.complete_http` |
| `fetch_member_quota` | `() -> dict \| None` | 猫粮额度快照（`balance` / `token_balance` / `usage` 等）；无凭证或失败为 `None`；**无**旧版 `limit`/`remaining`/`used` |
| `fetch_member_usage` | `(limit=40) -> dict \| None` | 猫粮流水；无凭证或失败为 `None` |
| `member_token` | `() -> str \| None` | 本机通用凭证 |
| `track_prompt` | `(*, kind, question, ...) -> bool` | 上报 OOS 等问题；失败静默 |

`complete` 无凭证时抛 `AiError`。

---

### install_member

`from core.modules.ntq_external.install_member import download_install_member, resolve_install_member_meta_url`

会员分卷安装包（需本机凭证）。齐套判定经 `Setup.runtime.member_parts_complete`；manifest 名见 `setup.contracts.MEMBER_MANIFEST_NAME`。

| 符号 | 说明 |
|------|------|
| `download_install_member` | 拉 meta + 分卷写入本地；已齐套且非 force 则跳过 |
| `InstallMemberError` | 下载/校验失败 |

入口装配见 `setup_bridge`（向 `Setup.runtime.set_package_fetcher` 注入）。

### member_mail_quota

`from core.modules.ntq_external.member_mail_quota import member_mail_quota, POLICY_TEXT`

| 符号 | 说明 |
|------|------|
| `member_mail_quota()` | 邮件代发额度；访客态含 `reason`；`policy` 恒返回 |
| `POLICY_TEXT` | 展示用政策文案（post_process 等可引用） |

### resolve_agent_policy

`from core.modules.ntq_external.ai import resolve_agent_policy`

`resolve_agent_policy(*, force_refresh=False) -> dict`

- **描述：** 可选同步/检查门面。**产品硬条件不在这里**：官网对 `Provider=ntq` 的每次 `chat/completions` 服务端注入 policy。本接口可失败，不阻断 Agent。
- **返回值：**

| 字段 | 说明 |
|------|------|
| `mode` | `framework` \| `product`（有会员凭证时为 product） |
| `ok` | 拉取成功为 True；失败为 False |
| `version` / `sections` / `error` / `reason` | 同步结果 |

开发可用 `NTQ_AGENT_POLICY_FIXTURE=1`。官网：配置 `ntq_ai.agent_policy` + 补全注入；`GET .../agent/policy` 可选。

---

### fetch_framework_index

`from core.modules.ntq_external.ai import fetch_framework_index`

`fetch_framework_index(*, force_refresh=False) -> dict`

- **描述：** 拉取官网可运营的「框架问题快速索引」（关键词 → wiki / 模块 / 代码落点）。**详细 wiki 仍在本机 App**；本接口失败时 Agent 工具 `lookup_framework_index` 回落本地 `framework_index.md`。
- **返回值：**

| 字段 | 说明 |
|------|------|
| `ok` | 成功为 True |
| `version` / `entries` / `issued_at` | 成功时的索引包 |
| `error` / `reason` | 失败：`missing_credential` / `fetch_failed` 等 |

开发可用 `NTQ_FRAMEWORK_INDEX_FIXTURE=1`。官网：`ntq_ai.framework_index` + `GET .../agent/framework-index`。

---

## contracts

本模块无独立契约文件；`Feedback` 与 `member_profile` 的返回结构即上表。`resolve_agent_policy` / `fetch_framework_index` 见上节。
