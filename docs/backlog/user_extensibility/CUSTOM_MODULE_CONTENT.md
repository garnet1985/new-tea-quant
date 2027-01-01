# Custom 模块内容布局与发现契约

**相关：** [DESIGN.md](./DESIGN.md) · [TODO.md](./TODO.md) · [EXTENSION_POINTS.md](./EXTENSION_POINTS.md)

用户扩展分三处：运算资产、`extension/`、custom 模块。发现经 `ModuleManager.list_content_roots(kind)`。

---

## 1. 三词表

| 概念 | 是什么 | 例子 | 不是 |
|------|--------|------|------|
| **模块（custom）** | 可开关的独立能力包 | `userspace/modules/<id>/` | 又多一个策略/标签实例 |
| **运算资产** | 用户日常写的计算逻辑 | `userspace/strategies/*` | custom 模块 |
| **extension** | core 直接消费的设置与代码 | `userspace/extension/{tags,tables,data_contract,data_source,adapters,post_processors,series_relation,agent}/` | 独立模块 |
| **全局配置覆盖** | 与某一 vertical 无关的本机覆盖 | `userspace/system/config/` | 模块内资产 |

关 custom 模块 = 该包 `core/` 下贡献的 tables / contracts / data_source / adapters / post_processors / series_relation / tags **退出发现**。

`modules.ntq_external` 是 `package: core`，路径 `core/modules/ntq_external/`，不可关。

---

## 2. 目录契约

```text
userspace/
  strategies/<name>/
  extension/
    tags/
    tables/
    data_contract/
    data_source/
    adapters/
    post_processors/
    series_relation/
    agent/
  modules/<module_id>/
    module_info.yaml          # package: custom
    core/
      tags/
      tables/
      data_contract/
      data_source/
      adapters/
      post_processors/
      series_relation/
  system/
    config/
```

脚手架写目标：`module` 为空时写 `userspace/extension/<kind>/`；指定 custom 模块时写 `userspace/modules/<id>/core/<kind>/`。

---

## 3. 发现顺序

`ModuleManager.list_content_roots(kind)`：

1. `userspace/extension/<kind>/`
2. 已启用、健康、`package: custom`、无 `typed_kind` 的模块，按装配序纳入 `root/core/<kind>/`
3. `data_source` 最后纳入 `core/modules/ntq_external/core/data_source/`。同名 key 先出现的胜出。

再与 core 官方种子合并（表：`core/tables`；契约：core data_contracts）。同名出现在两处则报错。

```mermaid
flowchart TB
  subgraph assets [运算资产]
    Strat[strategies]
  end
  subgraph ext [extension]
    Tags[tags]
    Tables[tables]
    DC[data_contract]
    DS[data_source]
    Adapters[adapters]
    PPP[post_processors]
    SR[series_relation]
    Agent[agent]
  end
  subgraph customMod [custom 模块 core]
    MTags[core/tags]
    MTables[core/tables]
    MDC[core/data_contract]
    MDS[core/data_source]
    MAdapters[core/adapters]
    MPPP[core/post_processors]
    MSR[core/series_relation]
  end
  OfficialDS[ntq_external/core/data_source]
  OfficialDS --> DS
  DS --> MDS
  Tables --> MTables
  DC --> MDC
```

**边界：** infra / core 模块不得硬依赖某一 custom 包；发现只经 Module Manager + 内容根聚合。软 import + gate 可以。

---

## 4. post_process

| 层 | 位置 | package |
|----|------|---------|
| 调度引擎 / Dispatcher / BaseAdapter 协议 | `core/modules/post_process/` | `core`（不可关） |
| Adapter | `userspace/extension/adapters/<name>/` 或模块 `core/adapters/<name>/` | extension 或随 custom |
| 编排声明 | `userspace/extension/post_processors/<key>/` 或模块 `core/post_processors/<key>/` | extension 或随 custom |

typed 投影 `typed.post_process.<key>` 表示编排开关，不是内容所在目录。

---

## 5. API 锚点

| 能力 | 入口 |
|------|------|
| 内容根列表 | `ModuleManager.list_content_roots(kind)` → `ContentRoot` |
| kind 常量 | `module_manager.constants` |
| 单名解析 | 按发现顺序在各根下解析；返回所属 `ContentRoot` + 路径 |
| 脚手架 | 业务 Facade 接受可选 `module`；空则写 `extension/` |

脚手架种子在 `userspace/system/templates/`（`PathManager.get_*_scaffold_template`）。
