# NtqExternal — 架构

**模块：** `modules.ntq_external` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

**归属：** `package: core`（`core/modules/ntq_external/`）。

## 职责与边界（结论）

把「与官网通信」收在一个模块里：

- 对外地址的唯一来源（`conf/site_target.py`）
- 会员资料查询与访客态归一化（`member_profile.py`）
- 会员 AI 通道的凭证、根地址与额度（`ai/`）
- Agent 产品准则可选同步（`ai/agent_policy.py`）；**硬注入在官网** `chat/completions`
- 应用内软反馈（`feedback/`）
- 向 `infra.trace` 登记官网发送端（`track/`）
- 公开演示 / 会员安装包下载（`install_demo.py` / `install_member.py`，经 `setup_bridge` 注入 Setup）
- 会员邮件代发额度（`member_mail_quota.py`）
- **官网续传** `core/data_source/`（NtqProvider + 官方 mapping/handlers）

**不做：** 登录注册流程、支付订单、模型密钥存储、会员资料本地缓存；不承载用户/第三方额外 data_source。

**边界约定：**

- 地址只从 `conf/site_target.py` 取；其他模块不得硬编码官网 URL。`conf/endpoints.py` 仅再导出 site_target，无第二套 path 字面量。
- 资料响应只含业务字段，不含凭证。
- 网络失败一律降级为 `unreachable`，不抛给调用方。
- 反馈失败返回 `False`，不影响主流程。
- **infra 不得依赖本模块**；本模块可依赖 `infra.setup` 门面 / contracts（分卷齐套），不得深挖 setup steps。

## 模块结构图

| 路径 | 层 | 职责 |
|------|----|------|
| `ntq_external.py` | Facade | 包根公开面：`site_urls`、`register_trace_endpoint` |
| `site.py` | 对外 | 页面地址集合，给其他模块调用 |
| `conf/site_target.py` | 配置 | 官网根地址与派生 URL；全应用唯一来源 |
| `conf/endpoints.py` | 配置 | 再导出 site_target（无静态 path 双写） |
| `member_profile.py` | 业务 | 读凭证 → 请求资料 → 归一化字段 |
| `member_mail_quota.py` | 业务 | 邮件代发额度 + `POLICY_TEXT` |
| `ai/member_channel.py` | 业务 | 会员凭证、AI 根地址、额度与流水、会员补全 `complete` |
| `ai/agent_policy.py` / `framework_index.py` | 业务 | Agent 准则 / 框架索引短时缓存 |
| `install_http.py` | 共享 | HTTPS 拉包、原子写、zip/sha |
| `install_demo.py` / `install_member.py` | 业务 | 演示包 / 会员分卷下载 |
| `setup_bridge.py` | 装配 | 向 Setup 注入 PackageFetcher |
| `feedback/` | 业务 | 反馈提交与提示偏好 |
| `track/__init__.py` | 装配 | 导入时登记 trace 发送端 |
| `core/data_source/` | 内容根 | 官网续传 mapping / handlers / providers（发现经 Module Manager） |
| `__test__/` | 测试 | 模块级公开契约 |

依赖方向：业务 → `conf/site_target`；反向不成立。infra → 本模块：**禁止**（生产）。

## 架构图

```mermaid
flowchart TB
  Caller --> Site[site_urls]
  Caller --> Profile[member_profile]
  Caller --> MemberAI[ai/member_channel]
  Caller --> Install[install_demo / install_member]
  Caller --> Feedback
  Site --> Conf[conf/site_target]
  Profile --> Conf
  Profile --> Mem[infra.membership]
  MemberAI --> Conf
  MemberAI --> Mem
  MemberAI -->|complete_http| InfraAI[infra.ai]
  Install --> Conf
  Install -->|member_parts_complete| SetupFacade[infra.setup Setup]
  Feedback --> Conf
  Track[track register] --> Trace[infra.trace]
  Track --> Conf
  Bridge[setup_bridge] -->|set_package_fetcher| SetupFacade
```

地址只从 `site_target` 出；资料与 AI 通道读本地凭证，不回传明文。会员补全经 `infra.ai.complete_http`，infra 不反向依赖本模块。

## 数据流（若有）

**页面地址**

```
调用方 → site_urls() → conf.site_target.{disclaimer,license,contact,register,doc}_url()
```

**会员资料**

```
Membership.read()
  ├─ 空 → 访客态（reason=missing）
  └─ 有 → GET member_profile_url（Bearer）
            ├─ 401 → 访客态（reason=rejected）
            ├─ 网络/超时/非 200 → 访客态（reason=unreachable）
            └─ 200 → 归一化（points / tier / is_pro / catfood / sync_access）
```

**反馈**

```
Feedback.submit → POST feedback_url（无 consent 门）
Feedback.note_task_success / snooze_prompt / disable_prompts → 本地偏好
```

**trace**

```
import core.modules.ntq_external
  → register_trace_endpoint()
  → TraceEndpointService.register(trace_url(), setup_without_consent=True)
```

## 依赖（结论）

| 依赖 | 用途 |
|------|------|
| `infra.project_context` | 运行环境与用户目录 |
| `infra.membership` | 读取本地通用凭证 |
| `infra.trace` | 登记发送端 |

被依赖方：`data_source`（会员资料）、UI/BFF（反馈、地址）、`infra.setup`（许可页地址）。

## 相关文档

- [README.md](../README.md)
- [公开 API](../API.md)
- [术语表](../glossary.yaml)
