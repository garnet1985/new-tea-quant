# Post Process — 决策

**模块：** `modules.post_process` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。

---

## DEC-01：协议与编排分离

**是什么：** 三层协议只描述扫描出口；干活在 Component。

**放弃了什么：** 把协议字段直接塞进 Component 的输出里

## DEC-02：PostProcess 不是 pipeline

**是什么：** 声明无序；执行序仅由依赖拓扑决定。

**放弃了什么：** 把 Component 做成流水线、前一步输出作为下一步输入

## DEC-03：一策略一份 StrategyScanReport

**是什么：** 多策略联合扫描时，每个策略一份 StrategyScanReport，会话顶层用 ScanSessionReport.strategies 集合。

**放弃了什么：** 把所有策略机会扁平成一份大报告

## DEC-04：不兼容旧 adapters 目录

**是什么：** 过时的 BaseOpportunityAdapter / scanner.adapters 已删除；所有后续处理走 PostProcess Dispatcher。

**放弃了什么：** 为旧 adapters 目录保留兼容层

## DEC-05：扫描页 UI 先写死 presenter（非插件系统）

**是什么：** 扫描结束后若某 enabled 方案跑过 `presenter` adapter，将其 return 写入

`report.post_process.ui.scan_report = { view: "presenter", props: <presenter return> }`。

FED 扫描页 **不另起面板**：机会明细对齐邮件模版（股票名+代码 / 机会信息）；表顶为策略、扫描日期（青）、总机会数。有 `view=presenter` 时追加回测列，并多一行回测整体（胜率 / 次数 / 平均收益 / 区间）。无 ui 载荷时只显示默认两列。

**写死入口（改这里时搜 SPECIAL-CASE DEC-05）：**

- 后端：`post_processor_executor.ui_contributions_from_outputs`（按 adapter 名 `presenter` 抽取）
- 前端：`containers/scan/presenterScanReport`（helpers）+ `scan.js` 机会表明细

**放弃了什么（本迭代）：** SSR HTML；通用 JSON 模板引擎；点击时再探测「有没有 presenter」。

**演进条件：** 再出现 **第二个** 会改变前端渲染的 adapter / model 时：

1. 把 `post_process.ui.<slot> = { view, props }` 收成版本化前后端契约；
2. 在 FED 放置解析/渲染引擎（view 注册表或声明式模板）；
3. 废掉对 `presenter` 字符串的特殊分支。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
