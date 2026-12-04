# 用户扩展能力 — 边界（目标向 0.8.0）

**状态：** 产品红线定稿；**机制细节与开放问题**见 [DESIGN.md](./DESIGN.md)（先澄清，再实施）。  
**目标版本：** 考虑在 **0.8.0** 落地机制（非 CMS）。  
**相关：** [TODO.md](./TODO.md)；现有 userspace 扩展（strategy / tag / post_process / data_source / …）；`ntq_external` 软依赖样板。

---

## 产品目标（一句话）

给用户 **自我扩展 app** 的能力：挂官方 hooks、用稳定 Facade、在固定 UI 槽位出现。  
**不做** 新的 Drupal/CMS：不开放任意关 core、不开放全局 alter、不开放任意注册页面/菜单。

---

## 三层模型（产品意图）

| 层 | 含义 | 可否 disable |
|----|------|----------------|
| **不可关核心** | `package: core` \| `system` | **否**（用户无权限改模块状态） |
| **可关扩展** | `package: custom`（含日后迁出的官方可选包，如 ntq） | **是** |

开关 **只由 `package` 决定**，不另设 `optional` 字段。核心配置只能 **userspace override**，不能靠关模块。细节与开放问题 → **[DESIGN.md](./DESIGN.md)**。

### 勘误：`module_info.package` 语义

旧备忘曾写：`module_info.package` = Python 包路径（如 `core.modules`）。  
**已废弃该含义。** 新语义为归属域 `core` \| `system` \| `custom`；Python import 路径由目录约定推导。详见 DESIGN「已拍板」。

**module vs 开关单元：**

- **module** = 代码与能力边界（Facade / contracts / 可测单元）。
- **开关单元** = Module Manager 清单中的一项（v1 倾向 1 目录 ≈ 1 `module_info` ≈ 1 开关；一包多 module 是否保留见 DESIGN A3）。

---

## 机制 1：Hooks（可扩展逻辑 = 我们注入的 callback）

- 用户能改/接的核心逻辑，**仅限于** 已挂上的 **具名 hooks / 协议 callback**（如 `StrategyHooks`、tag hooks、post_process 协议）。
- **注入点在哪，扩展面就在哪**；未注入处 = 故意不可扩展。
- 扩展也可 **不经 hook**，只在自身内部加逻辑，再通过 **稳定 Facade API** 调用 core——进不了主路径除非再走某个 hook。
- **Event（通知）**：只作旁路；**不作**主扩展手段；禁止演进成全局 `hook_alter`。
- 声明形态、运行时装配、BFF/UI 协议 → DESIGN 主线 4 与开放问题 H*。

---

## 机制 2：统一调度（发现 + 状态清单）

目标能力：

1. **发现**：约定根目录扫描（custom 模块根；typed userspace 是否投影见 DESIGN C*）。
2. **清单**：身份、`package`/`group`、enabled、兼容、健康、hooks/conf 摘要。
3. **调度**：只对「启用且可用」动手；坏包隔离。

落地模块名：**Module Manager**（见 DESIGN）。现有 `infra.discovery` 仍是扫描原语。

---

## 机制 3：UI = 固定插槽，不是模块拥有页面树

- 扩展 UI **必须进入** core 预留 slots；贡献 **DTO**，官方渲染器绘制。
- **暂不承诺**任意 template / 任意路由。
- BFF 固定路由编排；FED 不执行扩展前端代码。

---

## 明确不做

- 关闭 `data_manager` / `strategy` / `backtest_engine` 等不可关核心当「模块开关」。
- 全局事件总线作为扩展主路径；任意包改路由 / 改他人表单 / 改权限。
- 把 NTQ 做成可管理一切的 CMS 模块页（为开关而开关）。
- 运行时热插拔改写 Python import 图（以启动或任务前装配 + 配置开关为准）。

---

## 与现状的关系

| 已有 | 缺口 |
|------|------|
| userspace 多类扩展 + 部分 `is_enabled` + 协议 hooks | 官方扩展点清单已建：[EXTENSION_POINTS.md](./EXTENSION_POINTS.md)；与 Manager 关系见 DESIGN |
| Facade 调用 core | 稳定 API 边界写清 |
| 列表式 UI | 槽位模型 + DTO 协议 |
| `ntq_external` 软依赖 | `package: custom`；路径 `userspace/modules/`；随 zip 安装；可关；调用方 gate |
| `module_info` / discovery | 新 package/group/license/版本规则；Module Manager；Locale；conf |

---

## 验收口径（实现时）

1. 官方文档列出 **可 hook 面** 与 **不可扩展面**；
2. 存在 **发现 + enabled 清单**，坏包不拖死 core；
3. 扩展只出现在 **已定义 UI 槽位**；
4. 卸掉 / 关闭可选官网能力后，本机核心路径仍可用。

**实施门禁：** [DESIGN.md](./DESIGN.md) 中非「推迟」的开放问题关闭后，再开代码主线。
