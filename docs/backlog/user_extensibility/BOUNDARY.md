# 用户扩展能力 — 边界（目标向 0.8.0）

**状态：** 讨论定稿备忘，**尚未排期实现**。  
**目标版本：** 考虑在 **0.8.0** 落地机制（非 CMS）。  
**相关：** 本目录 [TODO.md](./TODO.md)；现有 userspace 扩展（strategy / tag / post_process / data_source / …）；`ntq_external` 软依赖样板。

---

## 产品目标（一句话）

给用户 **自我扩展 app** 的能力：挂官方 hooks、用稳定 Facade、在固定 UI 槽位出现。  
**不做** 新的 Drupal/CMS：不开放任意关 core、不开放全局 alter、不开放任意注册页面/菜单。

---

## 三层模型

| 层 | 含义 | 可否 disable |
|----|------|----------------|
| **Core** | 系统骨架（`core/infra` + 业务核心 modules） | **否** |
| **Plugin（可选）** | 可替换能力包（样板：官网层 `ntq_external`） | 缺席或关闭后 core 仍可用（软降级） |
| **Userspace 扩展** | 用户自己的策略 / 标签 / 后处理 / 数据源等 | **是**（`is_enabled` 等） |

`module_info.yaml` 里现有的 `package:` 字段表示 **Python 包路径**（如 `core.modules`），**不是**本文件说的「发行/可替换 package」。命名拆分留待实现时再改声明；本备忘只定机制边界。

**Package vs module（机制约定）：**

- **module** = 代码与能力边界（Facade / contracts / 可测单元）。
- **package** = 安装 / 开关 / 分发单元；**一包可含多 module**，但用户扩展默认心智是 **1 包 ≈ 1 扩展**。
- 一包多 module 优先服务官方 plugin，不是用户扩展 v1 的必需要求。

---

## 机制 1：Hooks（可扩展逻辑 = 我们注入的 callback）

- 用户能改/接的核心逻辑，**仅限于** core 已挂上的 **具名 hooks / 协议 callback**（如 `StrategyHooks`、tag hooks、post_process 协议）。
- **注入点在哪，扩展面就在哪**；未注入处 = 故意不可扩展。
- 扩展也可 **不经 hook**，只在自身内部加逻辑，再通过 **稳定 Facade API** 调用 core（读数、扫描、写结果等）——进不了主路径除非再走某个 hook。
- **Event（通知）**：只作旁路（完成通知、telemetry 等），**不作**主扩展手段；禁止演进成全局 `hook_alter`。

---

## 机制 2：统一调度（发现 + 状态清单）

相对 hooks，这是当前更缺的一块。目标能力：

1. **发现**：约定根目录（userspace；以后可选 plugin 根）扫描扩展。
2. **清单**：类型、身份、是否 enabled、是否兼容当前 core、是否健康。
3. **调度**：任务与 UI 只对「清单中启用且可用」的扩展动手；坏扩展失败隔离，不拖垮 core。

现有 `infra.discovery` + 各业务 discovery 是基础；缺的是 **跨类型的扩展 registry / 状态面**，不是再发明一套模块内核。

---

## 机制 3：UI = 固定插槽，不是模块拥有页面树

- 扩展 UI **必须进入 core 预留的 slots**（列表项、设置小节、只读状态块等）。
- Core 壳（工作台导航、布局）由产品固定；扩展贡献 **元数据**（标题、摘要、设置 schema、说明），由槽位渲染。
- **暂不承诺**开放「自带任意 template / 任意路由」。若以后要 template，仅限 **官方槽位 × 官方 template 族**，不作通用模板引擎。
- BFF 继续编排；FED 消费「已启用扩展目录」类 DTO——与现策略/标签列表方向一致，需把 **槽位清单文档化**。

---

## 明确不做

- 关闭 `data_manager` / `strategy` / `backtest_engine` 等 core 能力当「模块开关」。
- 全局事件总线作为扩展主路径；任意 package 改路由 / 改他人表单 / 改权限。
- 把 NTQ 做成可管理一切的 CMS 模块页（为开关而开关）。
- 运行时热插拔改写 Python import 图（以启动或任务前装配 + 配置开关为准）。

---

## 与现状的关系

| 已有 | 缺口（留给 0.8.x） |
|------|-------------------|
| userspace 多类扩展 + 部分 `is_enabled` + 协议 hooks | 官方 **扩展点清单**（承诺可 hook 的面） |
| Facade 调用 core | 对扩展 **稳定 API** 边界写清 |
| 列表式 UI 发现 | **槽位模型** 产品化 |
| `ntq_external` 软依赖 | 可选 plugin 的「缺席仍可用」样板；不必先搬目录 |
| `module_info` / discovery | **跨类型 registry + 状态清单** |

---

## 验收口径（将来实现时）

用户扩展能力成立，当且仅当：

1. 官方文档列出 **可 hook 面** 与 **不可扩展面**；
2. 存在 **发现 + enabled 清单**，坏包不拖死 core；
3. 扩展只出现在 **已定义 UI 槽位**；
4. 卸掉 / 关闭可选官网 plugin 后，本机核心路径仍可用（延续当前软依赖方向）。
