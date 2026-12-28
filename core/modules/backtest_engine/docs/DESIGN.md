# Backtest Engine — 设计

**模块：** `modules.backtest_engine` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。按片算法的硬约束见 [SLICE_BASED_ALGORITHM.md](./SLICE_BASED_ALGORITHM.md)。

---

## 调度和买卖分开

标签和策略都要把一大批计算按时间往前推。如果各自写进程池和内存限制，同一台机器上的预算会对不上。调度放在这里，买卖和写库仍由调用方在钩子里做。钩子只表示「这一天到了」，不暗示该买还是该卖。

这不是通用任务队列。它认识标的、时间片和交易日历，所以放在业务模块，不放进基础设施。机器有多少内存、DuckDB 怎么开进程，仍用基础设施里的原语。见 [DEC-01](./DECISIONS.md)、[DEC-09](./DECISIONS.md)。拉行情的依赖顺序是另一套调度，不并进来。见 [DEC-10](./DECISIONS.md)。

## 两种跑法

标的之间不用互相看对方当天的数时，按只并行。全市场、长时间的截面可能比内存还大，就按时间片装进去、算完释放。片有多宽、预读多深，先用一小段探针量出来，而不是猜。见 [DEC-02](./DECISIONS.md)、[DEC-03](./DECISIONS.md)。

探针和正式跑用同一套钩子。业务不用为「试跑」再写一遍。见 [DEC-04](./DECISIONS.md)。

开几个进程、每片多大，由引擎默认值和各模块自己的 dispatch 配置决定。不读全局 worker 配置里的调度段，也不让用户在策略设置里写 performance。否则同一次回测会有三处数字，不知道听谁的。见 [DEC-06](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
- [按片算法](./SLICE_BASED_ALGORITHM.md)
