# Data Manager — 架构

**模块：** `modules.data_manager` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

## 模块结构图

提供 **Facade + 领域服务**：`DataManager` 管理单例、库初始化与表注册；领域逻辑在 **`core/data_services/`**，经属性链访问（`data_mgr.stock.kline.load`）。
公开 Facade：**`DataManager`**；跨模块类型见 **`contracts.py`**。

```mermaid
flowchart TB
  subgraph root["modules.data_manager"]
    INIT["__init__.py · DataManager"]
    CON["contracts.py · BaseTableNames / Tag* / normalize_delist_date"]
    FAC["core/data_manager.py"]
    DS["core/data_services/*"]
    UT["core/user_tables/UserTableOps"]
    SU["core/sample_universe"]
  end
  INIT --> FAC
  FAC --> DS
  FAC --> UT
  FAC --> SU
  CON -.->|类型契约占位| DS
```

| 层 | 职责 |
| --- | --- |
| Facade | `DataManager`：`initialize`、表发现/注册、领域属性 |
| 协调 | `DataService`：挂载 stock / macro / calendar / index / db_cache / backup_restore |
| 领域 | 各 `*_service` 封装表读写 |

---

## 主路径

这里只读已经落在库里的表，不负责从网上抓，也不负责把数据键签发给策略。启动时建好基线表，再扫目录里的 `schema.py`：系统表在 `core/tables`，必须带 `sys_` 前缀；自己加的表在 `userspace/extension/tables`，以及已启用 custom 模块的 `core/tables`。

```mermaid
sequenceDiagram
  participant Caller as 契约或脚本
  participant DM as DataManager
  participant Disk as 表目录
  participant DB as 数据库
  Caller->>DM: 初始化
  DM->>DB: 建基线表
  DM->>Disk: 发现 schema.py
  DM->>DM: 登记对应的模型
  Caller->>DM: stock 或 macro 等
  DM->>DB: 按领域读取
  DB-->>Caller: 行
```

新加的表要重新发现之后才能看见。PostgreSQL 上物理表名可以带 schema；MySQL 仍用逻辑名。股票、宏观、日历这些服务不从包根单独导出，只挂在 `DataManager` 下面。开发用的样本股票名单也在这里，抓取那边只消费这份名单，不自己保存另一份。

---

## 职责与边界（结论）

**In scope：** 已落地表读写、领域查询、Model 实例化、开发样本股票宇宙  
**Out of scope：** 抓取（`data_source`）；`DataKey` 签发（`data_contract`）

---

## 相关文档

- [API.md](../API.md)
- [股票维度表](./STOCK_DIMENSIONS.md)
- [glossary.yaml](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)
