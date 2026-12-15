# Data Source — 决策

**模块：** `modules.data_source` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。API 以根目录 [API.md](../API.md) 为准。

---

## DEC-01：决策 1：Schema 以数据库表为准

**决策：** `CONFIG.table` 绑定已注册表；`load_schema()` 为唯一字段契约。

---

## DEC-02：决策 2：单一入口 `DataSourceManager.execute` / `renew`

**决策：** discover → 建 handler → scheduler 拓扑执行。

---

## DEC-03：决策 3：数据源之间串行 + 拓扑序

**决策：** `DataSourceExecutionScheduler` 拓扑排序；reserved dependency 由 `reserved_dependencies` 解析。

---

## DEC-04：决策 4：Provider 全量发现、Handler 按名取用

**决策：** 初始化发现全部 Provider；handler 按 `provider_name` 取用。

---

## DEC-05：决策 5：TQDM 在 import 时禁用

**决策：** `base_handler` 加载时设 `TQDM_DISABLE=1`。

---

## DEC-06：决策 6：日期范围无独立 RenewManager

**决策：** 由 `DateRangeService` / `date_range_helper` / `RenewCommonHelper` 统一计算；已删除未接入的 RenewManager 与三模式 RenewService 占位实现。

---

## DEC-07：决策 7：样本股票宇宙不在本模块

**决策：** 系统内保留哪些股票由 `DataManager.sample_universe` 决定。本模块只在抓取切片与写库过滤时消费，不持有名单文件或 Facade API。

---

## DEC-08：决策 8：官网续传与中转站 crawl 分 SSOT

**决策：** Desktop / 用户机默认走官网 `ntq` 续传，内容根在 **`ntq_external/data_source/`**（与会员同包，可关）。中转站 Tushare/AKShare crawl 只以 Drupal 模块 `ntq_data/crawl_handlers.zip` 为部署包（覆盖同一棵树的 mapping + handlers，不改 providers）。两套不是「部署滞后」关系，勿在开发机无意覆盖。不设独立 quant 包 `ntq_data`。

**影响：** 改 crawl 逻辑须改 zip；改续传逻辑只动 Desktop `userspace/modules/ntq_external/data_source`。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
