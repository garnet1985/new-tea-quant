# Agent 0.6.2 — 未竟与靠后

从旧专题收口后留下的开口。实现时直接改代码 / 模块文档，不必再开长文。

---

## 可接着做（可选薄刀）

| ID | 项 | 说明 |
|----|----|------|
| **RT.6** | 跨日双源分述 | 「最近一周含今天」：历史库 + 当日实时分述来源；禁止混成同一库。报价链已有 RT.1–4 |
| **RT.7** | 有价仍不荐股金标 | 文案已禁升维；可加一条金标：带现价仍走 redline/advice，不升维 |
| **RD5** | present 薄补 | FED 对照可薄；LLM 金标可续（静态闸已有） |
| **P6** | Drupal 现网 policy | 本地+install 已对齐；**现网站点**需后台导入 / `drush cim` 才吃到新 redlines |
| **C-live** | 真库量一局 Lab | `export NTQ_AGENT_LAB=1`（或 `touch userspace/system/agent/lab/enabled`）→ 跑场景 → `python -m core.modules.agent_legacy.evaluate.lab tag -1 baseline` → 再跑 → `lab compare baseline -1` |

---

## 已拍板

| 项 | 决定 | 说明 |
|----|------|------|
| **凡 nav 必 LLM** | **硬规则** | agent 核心是 nav；nav 错则后链必错。凡分流决策（root / search·explain·work 支路 / pending confirm·clarify·revise·abort）产品路径进模型；正则只作无 provider / 失败弱兜底。禁止再堆「编译用户话」正则当主闸。 |
| **Nav `confirm`** | **去掉粗 action** | 澄清/认计划是 intent **子链私有**（work `pending` 等）。模型误标 `confirm` 在 parse/coerce 静默改写，不作 root。 |
| **记忆 Q1** | **不做自然语言静默写 Global** | 「以后用英文」这类话**不会**自动写进跨会话偏好。可靠路径：设置页 / `Agent.remember`。若以后要 NL→Global，需单独产品确认，不是默认。 |
| **记忆 Q2 / Task** | **仅多步作业开 Task** | 一步问一步答（explain/search/chat…）不建 Task。计划→确认→执行、扫描借数据等多步 work 才 `ensure_worker_task` / pending。 |

---

## 诚实缺口（已知不挡主线）

| 项 | 说明 |
|----|------|
| `config_ops` 写盘 | 仅引导配置页；不进 handoff |
| 细 Nav kind / 公共 pattern 引擎 | 有行为差再加；以后再抽 |
| 多 session 并行聊天 | Phase 1 不做；单 session + Global/Task/Recent 够用 |

---

## 靠后 / 本版不做

| 话题 | 锁定方向（备查） | 何时开 |
|------|------------------|--------|
| **Locale（P7）** | 回答语言：用户明示 > UI locale > 默认；少黑话、少中英混杂；异语时括号标 UI 可见名 | 0.6.2 后 |
| **语气（P8）** | 涂层，非第四柱；不挡准度 | 靠后 |
| **模块驾驭（P10）** | 终端会用 + custom 找得到文档入口：能力矩阵、短剧本、`framework_index`；**不**现场挖 core | **先跳过**；需要时开，可挂 `user_extensibility` |
| **识图（P11）** | 辅助上下文，走 ntq；复杂度高则整能力推迟 | **本版不做** |
| **重型调查链** | 不把调用链追查当产品；报错仍用普通工具 + 文档 | **本版不做** |

---

## 边界备忘（已落地精神，仅站点同步开口）

- 我们是**工具**：解读数字与结构；不为盈亏负责；不做投顾荐股。  
- **本地：** 工具沙箱、Nav、流程、开源 wiki、弱红线。  
- **远端（仅 ntq）：** 强制 `agent_policy`、选模/猫粮；放宽时本地与远端口径一起改。  
- **BYOK：** 工具 + 开源说明书可用；输出自担。

---

## work lane 速查（给 extensibility）

| lane | 作用域 |
|------|--------|
| `strategy` / `tag` | 运算资产（strategies / tags） |
| `data_ext` | 某个 custom 模块内 tables / contract / data_source / post_process |
| `data_ops` | renew / 预览等运行操作 |
| `config_ops` | 全局配置（data.json / markets）；不进模块包 |

实现：`core/modules/agent/core/intents/work_lanes.py`（legacy 归档仍有一份对照）。

---

## 修订

| 日期 | 说明 |
|------|------|
| 2026-12-09 | 自多份已收口专题抽出未竟项并文件 |
