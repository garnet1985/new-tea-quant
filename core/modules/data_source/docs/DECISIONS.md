# Data Source — 决策

**模块：** `modules.data_source` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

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

**决策：** 用户机默认走官网 `ntq` 续传，内容根在 **`userspace/extension/data_source/`**，随 `userspace.zip` 安装。`core` 不放 mapping、handlers、providers。用户改自己的数据源或删掉这套续传，只动 userspace。中转站与用户机是同一套代码：中转站写入 Tushare token，并把 Drupal 模块 `ntq_data/crawl_handlers.zip` 解压到同一目录，覆盖 mapping、handlers 和 providers。已有的 `auth_token.txt` 留下。两套 handler 不并存。不设独立 quant 包 `ntq_data`。

**影响：** 改默认续传只动 userspace 这份 data source；改抓取 handler 或 provider 改 crawl zip，再一键部署。安装包和 crawl 包都不带 Tushare token。

---

## DEC-09：列表状态看上次更新和声明的步长

**决策：** 每个数据源在 `renew.update_every` 里写明多久更新一次。上次成功更新的市场日记在 `sys_cache_kv`，键是 `renew.last_checked.<数据源>`。缓存里还没有记录时，按现有数据补记一次：有日期的用来源自己的最新数据日，复权用 `event_date`，快照表有 `last_update` 就用它。没有可补的日期时，记成需要更新。成功更新后改写成这次的市场日。列表状态和一键更新都按「上次更新 + 步长」判断。日频用市场日的天数差，月频、季频用已经结束的月份或季度。更新至仍显示数据日期。拉数起点仍读 `sys_meta_data_renew_progress`。

**放弃：** 用表里有没有行、或每个实体的数据日期是否顶到截止日来判断状态。也放弃给各业务表加一列上次更新日。

---

## DEC-10：更新进度按耗时加权，数据包和批次接在同一条上

**决策：** 总进度按各数据源上次完整更新的耗时加权，大表占大部分。一个数据源里的数据包和随后的批次算进同一条进度，导完数据包时如果还要按批拉，这一源不能先到 100%。界面开始新的更新时只读这一次的进度文件，还没写出来就从 0 显示。

**放弃：** 每个数据源在总进度里各占一份；数据包阶段单独把当前源走满。

---

## DEC-11：缓存和分组包由官网计划决定

**决策：** 客户端把按起点排好的股票区间交给官网。官网在与缓存有重叠的股票达到设置的覆盖率时，给出缓存包，并且只列出这些股票。重叠的日期走缓存；缓存之前或之后的日期留作缺口，按开始日收组：组内起点相差不超过设置的天数，只数不超过这张表的单批上限。超过一年的区间从结束日往回切，切完后结束日提前，再按起点和同样还没补完的股票合并。客户端按数据包的截止日从早到晚导入，缓存行只写给包上列出的股票。计划没回来时，仍按起点相近分批拉取。

**放弃：** 整段都落在缓存里才使用缓存。月线或其它周期把起点拉到缓存窗口之前时，近端那几天本来就在缓存里，不应整只股票改走现做的包。

---

## DEC-12：官网一批返回空的 500 时拆开再拉

**决策：** 按批续传仍先按计划里的只数和窗口请求。官网若返回空的 HTTP 500，客户端把这一批按股票对半拆开再拉；只剩一只时再按日期拆。拆开后的行照常入库。

**放弃：** 一批失败就停掉整次更新；也放弃在客户端先把计划里的单批只数改小。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
