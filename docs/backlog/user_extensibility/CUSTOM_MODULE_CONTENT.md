# Custom 模块内容布局与发现契约

**状态：** 已拍板方向；发现聚合与写路径按本文落地。  
**相关：** [DESIGN.md](./DESIGN.md) · [TODO.md](./TODO.md) · [EXTENSION_POINTS.md](./EXTENSION_POINTS.md) · Agent lanes [OPEN.md](../agent_0_6_2/OPEN.md)

> 把「用户扩展」从扁平 `userspace/extensions/` 收进 **custom 模块包内**。  
> **strategy / tag** 仍是运算资产，不是模块。  
> **post_process 引擎**留 `package: core`；用户贡献的 adapter / 编排进 custom。  
> **series_relation 引擎**仍 `package: core`；**场景**在官方 custom `ntq_series_relation/series_relation/`（内容 kind `series_relation`）。整包迁 custom 另案。

---

## 1. 三词表

| 概念 | 是什么 | 例子 | 不是 |
|------|--------|------|------|
| **模块（custom）** | 可开关的**扩展功能**包 | `userspace/modules/<id>/`（含 `ntq_external`、演示 `ntq_demo`） | 又多一个策略/标签实例 |
| **运算资产** | 用户日常写的**计算逻辑** | `userspace/strategies/*`、`userspace/tags/*` | custom 模块 |
| **全局配置覆盖** | 与某一 vertical 无关的本机覆盖 | `system/config/markets/`、`data.json`、database | 模块内资产 |

关 custom 模块 = 该包贡献的 tables / contracts / data_source / adapters / post_processors **退出发现**（与 Module Manager disable 语义一致）。

---

## 2. Custom 包内目录契约

```text
userspace/modules/<module_id>/
  module_info.yaml          # package: custom
  # Python 包体（现有；activate_custom 可 import）
  tables/                   # 本模块表（原 extensions/tables）
  data_contract/            # 本模块契约（原 extensions/data_contract）
  data_source/              # 可选：本模块 handlers（及本模块 mapping 约定见实施）
  series_relation/<key>/    # 可选：序列关系场景（settings + results）
  post_process/
    adapters/<name>/        # 扩展方式 1：Adapter
    post_processors/<key>/  # 扩展方式 2：后处理编排
  docs/                     # 可选；给人读
```

**明确不做（本期）：**

- custom 内挂 **agent tools**（防 token 滥用）；Agent 覆盖在 `userspace/system/agent/`
- ~~**series_relation** 场景迁入模块~~（已：`ntq_series_relation`；引擎仍 core）
- 把 strategy / tag 改成 custom 模块

**仍留在全局的口子：**

| 口子 | 路径 |
|------|------|
| market rules 覆盖 | `userspace/system/config/markets/{id}.json` |
| data.json / database / worker 等 | `userspace/system/config/` |
| Agent 本机覆盖 | `userspace/system/agent/`（tools / templates / prompts） |
| strategies / tags | 运算资产根；不迁入 custom 定义 |

---

## 3. 发现顺序

**只扫描** `ModuleManager.list_active()` 中：

- `package == "custom"`
- `typed_kind` 为空（跳过 `typed.post_process.*` 等投影）
- `health == "ok"` 且已启用

按装配拓扑顺序，对每个模块根拼接上表相对路径；目录存在则纳入该 kind 的内容根列表。

再与 **core / 官方种子**合并（表：`core/tables`；契约：core data_contracts；等——各域原有规则不变）。

**无 `userspace/extensions/`：** 目录已删除；内容只来自启用的 custom 模块子树（及 tags/strategies / system）。不留扁平兼容。

**官网续传：** `userspace/modules/ntq_external/data_source/`（与会员同包；关 `ntq_external` = 续传源退出发现）。不设独立 `ntq_data` 包。

**序列关系场景：** `userspace/modules/ntq_series_relation/series_relation/`（引擎仍 core；关本包 = 场景退出发现）。

**官方演示包：** `userspace/modules/ntq_demo`（`group: official`，可关）承载标明的演示表 / 契约 / 后处理 / 样例 data_source。

```mermaid
flowchart TB
  subgraph assets [运算资产_非模块]
    Strat[strategies]
    Tags[tags]
  end
  subgraph globalCfg [全局覆盖]
    Markets[system/config/markets]
    DataJson[system/config/data.json]
  end
  subgraph customMod [custom模块_扩展功能]
    Tables[tables]
    DC[data_contract]
    DS[data_source]
    PPA[post_process/adapters]
    PPP[post_process/post_processors]
  end
  CorePP[core_modules.post_process引擎]
  CorePP --> PPA
  CorePP --> PPP
  DM[DataManager_ContractIssuer] --> Tables
  DM --> DC
```

**边界：** infra / core 模块 **不得硬依赖**某一 custom 包（含 `ntq_external`）；发现只经 Module Manager + 内容根聚合。软 import + gate 可以。

---

## 4. post_process：两种扩展 vs 引擎

| 层 | 位置 | package |
|----|------|---------|
| 调度引擎 / Dispatcher / BaseAdapter 协议 | `core/modules/post_process/` | `core`（不可关） |
| 用户 Adapter | `userspace/modules/<id>/post_process/adapters/<name>/` | 随 custom |
| 用户编排（post_processor 声明） | `userspace/modules/<id>/post_process/post_processors/<key>/` | 随 custom |

typed 投影 `typed.post_process.<key>` 仍表示**编排开关**，不是「内容所在的代码模块」。内容根只认 userspace custom **代码**模块目录。

官方演示 adapter / processor / 表 / 契约 / 样例源：统一在 **`ntq_demo`**（随 userspace.zip），**避免双写**。

---

## 5. 迁移动线（无兼容垫片）

1. **契约文档**（本文）  
2. **发现聚合 API**（`ModuleManager`：启用 custom → 内容根）  
3. **post_process** 列举/加载切到模块子树（引擎不动）  
4. **tables / data_contract / data_source** 同理  
5. **Agent / CLI 脚手架**写入指定 custom 模块子树（须 `module`）  
6. 手册或脚本：把现有扁平扩展**搬进**所选模块包后删除旧路径  

0.x：**不**保留扁平 extensions 读写兼容；未搬迁的旧资产不会被发现。

---

## 6. 与 Agent work 二次分流

| work lane | 作用域 |
|-----------|--------|
| `strategy` / `tag` | 运算资产轨（strategies / tags） |
| `data_ext` | **某个 custom 模块**内增改 tables / data_contract / data_source / post_process adapters·编排 |
| `data_ops` | renew / 预览等运行操作（非包布局） |
| `config_ops` | 全局配置轨（data.json / markets）；**不**塞进模块包 |

Lane 速查见 [agent_0_6_2/OPEN.md](../agent_0_6_2/OPEN.md)；实现 `work_lanes.py`。

---

## 7. API 锚点（实施）

| 能力 | 入口 |
|------|------|
| 内容根列表 | `ModuleManager.list_content_roots(kind)` → `ContentRoot` |
| kind 常量 | `module_manager.constants`（`tables`、`data_contract`、`data_source`、`post_process_*`、`series_relation`） |
| 单名解析 | 按发现顺序在各根下解析；返回所属 `ContentRoot` + 路径 |
| 脚手架 | 业务 Facade（DataManager / PostProcess / …）接受 **`module`**（custom 模块名）；写入 `record.root / <rel>` |

脚手架种子统一在 `userspace/system/templates/`（`PathManager.get_*_scaffold_template`）；用户内容发现一律 `list_content_roots`。
