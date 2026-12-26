# Machine Capacity — 决策

**模块：** `infra.machine_capacity` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。

---

## DEC-01：D1：去掉旧字段兼容

不再识别 `main_process_reserve_mb`、`dispatch_memory_budget_mb`；只认 `memory_floor_mb` / `memory_budget_mb`。

---

## DEC-02：D2：门面承载全部实现

模块体量小，解析逻辑内联在 `MachineInfo`；不拆空 `core/` 包。

---

## DEC-03：D3：Windows `get_disk_type` 不按 path 选卷

**是什么：** Linux/macOS 按 `path` 所在挂载点推断介质；Windows 用 `Get-PhysicalDisk.MediaType` 汇总本机盘，**忽略** `path`。

**为什么：** Win 上按卷映射到 PhysicalDisk 要多跳 WMI，收益低；当前调用方（trace 等）只需粗分 ssd/hdd/unknown。

**影响：** 混盘机器上 Windows 可能返回 `unknown` 或偏向多数介质；若以后要按数据目录精确选盘，再补卷→磁盘映射。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
