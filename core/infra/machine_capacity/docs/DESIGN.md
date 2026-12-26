# Machine Capacity — 设计

**模块：** `infra.machine_capacity` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 预算和保底分开

worker 能用的内存不能把整机可用内存算进去。`memory_floor_mb` 是必须留给系统和主进程的空闲，不参与 worker 预算。`auto` 时按总量和当前可用估算，避免一台小内存机器把保底设成 0。

`memory_budget_mb` 显式给出就直接用，并有下限，这样调度方写死预算时结果可预测。`auto` 时用扣除保底后的可用内存乘以比例，再夹在上下限里，避免一次探测把预算打到接近 0 或占满内存。没有 psutil 时两边都落到固定回退值，探测失败仍能开最少一个 worker。

可用核数是 `max(1, cpu_count − reserve_cores)`。至少留 1，是为了探测异常时任务仍能跑，而不是算出 0 个 worker。

## 磁盘类型只做粗分

调用方（例如 trace）只要知道大概是 ssd、hdd 还是 unknown。Linux 和 macOS 按路径所在挂载点看介质。Windows 不按 path 选卷，见 [DEC-03](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
