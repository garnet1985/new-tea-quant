# Data Manager — 决策

**模块：** `modules.data_manager` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。API 以根目录 [API.md](../API.md) 为准。

---

## DEC-01：决策 1：Facade 与单例

**决策：** 默认进程内单例（锁 + 双重检查）；`force_new` 用于测试/隔离。  
**影响：** 多进程每进程各自 `DataManager`。

---

## DEC-02：决策 2：表定义在 `core/tables`、`userspace/extension/tables` 与 custom 模块 `core/tables`

**决策：** 递归发现 `schema.py`；core 强制 `sys_` 前缀。

---

## DEC-03：决策 3：领域服务属性链

**决策：** 经 `stock` / `macro` / `calendar` / … 属性访问，不包根导出各 Service 类。

---

## DEC-04：决策 4：样本股票宇宙属于 DataManager

**决策：** `use_sample_stock_list` 决定系统内保留哪些股票，经 `DataManager.sample_universe` 访问。data_source 只消费该宇宙（抓取切片 / 写库过滤），不持有名单文件或 API。

---

## DEC-05：`BaseTableNames` 叶模块 + contracts 再导出

**采用：** 全量 `sys_*` 表名枚举放 `base_tables.py`（无依赖 tag_service）；`contracts` 再导出；内部服务优先 `BaseTableNames.*.value`，UT 校验枚举 ⊆ `core/tables` schema.name。  
**理由：** 避免 contracts↔tag_service 环；散落字面量收敛到单一枚举。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
