# Strategy — 决策

**模块：** `modules.strategy` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。版本与指纹见 [VERSIONING.md](./VERSIONING.md)。边界笔记见 [notes/BOUNDARY_NOTES.md](./notes/BOUNDARY_NOTES.md)。

---

## DEC-01：设计点：归因不附在单次回测上

- **采用：** 平时的模拟只回测。对照用 `sea` / `spa` / `soa` 另开。
- **放弃了什么：** 一次 simulate 里顺便解释旋钮。
- **理由：** 归因是事后对照，不是因子挖掘，也不改平时 Run 的含义。
- **影响：** 没有当前 settings 对应的主 version 时拒绝该层归因。

---

## DEC-02：设计点：一套副本，三个命令

- **采用：** 顶层 `inputs` 一套身份，命令只决定补到哪一层。
- **放弃了什么：** 机会盘点、价格、组合各养一套副本。
- **理由：** 分层是为了懒执行，不是为了三套格子。
- **影响：** 轴只写顶层 `inputs`。写在层块里直接报错。

---

## DEC-03：设计点：主答案是扫描曲线

- **采用：** 其余固定，只动一个轴，画出曲线和排名。怀疑交互时再声明 `joint_sweep`。
- **放弃了什么：** 把每格差分讲成因子贡献度，或附单笔 SHAP。
- **理由：** 默认匹配「一次改一个数」。联合扫描只在怀疑交互时加。
- **影响：** 贡献度章和单笔 SHAP 附录已不计算。全轴 `cross` 能展开，报告仍按单因素讲，口径未定。

---

## DEC-04：设计点：资金分配单独一轮

- **采用：** `allocation` 单独做单因素扫描，锚定当前主版本，复用机会盘点。
- **放弃了什么：** 把分配轴写进共用的 `inputs`。
- **理由：** 组合层的主问题是钱有没有买到，不应把账户差再讲成一遍因子贡献。
- **影响：** 未写 `allocation` 时按当前 settings 出默认档。声明之后，单票上限、Kelly 系数、每笔手数不自动加扫。

---

## DEC-05：设计点：归因跟着策略 version

- **采用：** 归因组按环境指纹加上主版本分开。界面只显示当前主版本那一组。
- **放弃了什么：** 一组只按环境指纹，换版本后仍叠在当前结果上。
- **理由：** 对照的基准是当时的主 version，不是整个环境里所有号。
- **影响：** 不删除旧报告。`parent_version_id` 是组属于哪个策略 version；`baseline_version_id` 仍是对照用的基准格。

---

## DEC-06：D15: 一次完整回测 = 一个 version。

**一次完整回测 = 一个 version。** 三步（enum / price / portfolio）共享该号。禁止「一步一个 version」或树状/DAG 版本。

---

## DEC-07：D16: 指纹主键是 `(execute_fp, env_fp)`。`execute_fp` 哈希 **这次回

指纹主键是 `(execute_fp, env_fp)`。`execute_fp` 哈希 **这次回测可逆的全部执行输入**（effective settings + scope 等），不是某一步的子集。

---

## DEC-08：D17: 同 env + 同 effective：补跑缺失步、或复写任一已跑步 → **version 号不变

同 env + 同 effective：补跑缺失步、或复写任一已跑步 → **version 号不变**，写入同一 `{vid}/`。

---

## DEC-09：D18: 同 version 上复写上游步：该 version 内 **下游产物删除（作废）**，步进器回到未

同 version 上复写上游步：该 version 内 **下游产物删除（作废）**，步进器回到未跑；号不变。禁止留下会撒谎的旧下游报告。

---

## DEC-10：D32: 切换/恢复 version（用户确认后）会改 `settings.py`。

**切换/恢复 version（用户确认后）会改 `settings.py`。** 这是显式恢复，不是静默。

---

## DEC-11：D33: 运行与「当前选中哪个 version」无关。

**运行与「当前选中哪个 version」无关。** 始终用当前 `settings.py` 算出的 `execute_fp` + **当前** `env_fp` 查找：命中则进缓存（除非强制重跑）。选中 v4 只决定看哪份报告，不决定写到哪。

---

## DEC-12：D19: 按功能块拆

**按功能块拆**（`core` / `data` / `goal` / `sampling` / `simulation` / `portfolio` / `market_id` …），**不按步骤拆**。费率不在策略功能块：SSOT 为 `market_rules`。

---

## DEC-13：D20: 步骤只 **声明依赖哪些功能块**（清单写在引擎，用户不可改）。声明用于执行与校验，**不**把指纹

步骤只 **声明依赖哪些功能块**（清单写在引擎，用户不可改）。声明用于执行与校验，**不**把指纹粒度切到步骤。

---

## DEC-14：D21: 现阶段保持单个 `settings.py`。

**现阶段保持单个 `settings.py`。** 按功能拆多文件是后续 UX，优先级低；仍禁止 `enum.yaml` / `price.yaml` / `portfolio.yaml`。

---

## DEC-15：D22: effective = 白名单抽取功能块 + canonicalize

**effective = 白名单抽取功能块 + canonicalize**（默认值、数值 coerce、去掉空占位 / UI 草稿 key）。

---

## DEC-16：D23: 执行与指纹 **只使用** 这份 canonical effective。胶囊「设置已变更」也只比它

执行与指纹 **只使用** 这份 canonical effective。胶囊「设置已变更」也只比它，不比对原始 JSON 外形、不比对切步填的非 effective 字段。

---

## DEC-17：D24: `settings → effective` 是投影（丢掉「其他」字段）。`effective → 

`settings → effective` 是投影（丢掉「其他」字段）。`effective → settings` 是把白名单字段 **merge 回** 完整 settings，「其他」保留。不是双射。

---

## DEC-18：D25: `{vid}/` **必须归档当时完整 settings**（运行时 + 其他）。canonical

`{vid}/` **必须归档当时完整 settings**（运行时 + 其他）。canonical effective 可另存作缓存；core/env 变了不得用新算法重算旧 effective 去命中。

---

## DEC-19：D26: 不影响回测结果的字段进非 effective（现有方向：`meta` / `is_enabled` 

不影响回测结果的字段进非 effective（现有方向：`meta` / `is_enabled` / `scanner` / `enumerator`）。白名单 section 内的 UI 草稿 key 必须从投影剔除。`analysis` 已退役，残留块不进指纹。

---

## DEC-20：D34: `execute_fp`

**`execute_fp`**：`hash(FingerprintCalculator.extract_execute_payload(settings, entity_ids=...))`。白名单：`strategy_settings/execute_fp_whitelist.py`。抽取：`StrategySettings.extract_execute_settings`。settings = 白名单功能块；scope = 标的快照。区间已在 `simulation` 内。

---

## DEC-21：D35: `env_fp`

**`env_fp`**：用户改 settings/scope **回不去** 的执行环境。NTQ/core 版本、策略 hooks 源码、当前库身份（类型、主机、端口、库名或 DuckDB 文件路径）、合约映射等。账号和密码不进指纹。

---

## DEC-22：D36: 不引入第三种 fp。

**不引入第三种 fp。** scope 进 `execute_fp`，不要再塞进 `env_fp`。解析出的 `entity_ids` 是这次回测的标的快照，属 scope → `execute_fp`；**不要双边哈希**。胶囊「设置已变更」仍 **只比 settings 投影**，不比整个 `execute_fp`。

---

## DEC-23：D27: 旧 `{vid}/` **禁止 cache hit、禁止补步、禁止写入**。报告仍可打开、可对比、可

旧 `{vid}/` **禁止 cache hit、禁止补步、禁止写入**。报告仍可打开、可对比、可恢复进 `settings.py`。

---

## DEC-24：D28: 禁止

**禁止**因 env 变化原地覆盖 `{vid}/` 产物。

---

## DEC-25：D29: 运行始终 D33。查找 `(execute_fp, 当前 env_fp)`，命中或新建；**绝不写回

运行始终 D33。查找 `(execute_fp, 当前 env_fp)`，命中或新建；**绝不写回**失效目录。

---

## DEC-26：D30: UI：失效 version 标「环境已更新 / 仅供查阅」——指 **这份产物只读**。

UI：失效 version 标「环境已更新 / 仅供查阅」——指 **这份产物只读**。

---

## DEC-27：D31: 已由 D40 取代。

**已由 D40 取代。** 旧口径：env 一变不批量删；keep-N 按未 pin 的旧 version 号切。

---

## DEC-28：D37: 当前 execute 身份在当前 env 下还没有 version：

**当前 execute 身份在当前 env 下还没有 version：** 胶囊可挂最近一次同 settings 的旧号 +「环境已更新」+「当前环境尚无结果」。主按钮「在当前环境回测」。0.x 不做自动迁移。

---

## DEC-29：D40: 清理主键是 `env_fp`。

**清理主键是 `env_fp`。** 当前环境整组保留。过时环境最多留 N 组（`retention.simulation_results_max_stale_envs`），超出删最旧一组（simulation 号 + 对应归因组）。没有 pin。环境变了不立刻物理删除。

---

## DEC-30：D38: 工作台占用：

**工作台占用：** 前端长期只持有草稿。胶囊「设置已变更」= 草稿 execute 投影 vs **当前选中 vid 的 freeze**（`effective_settings`）。「文件已更新」= 草稿 vs 当前 `settings.py`，rev 为文件字节 sha256。进页 / 设置区 focus / Run·Persist / 恢复前探测磁盘；草稿干净且 rev 变了则静默灌盘，草稿脏且 rev 变了则冲突框。Persist/Run/恢复带 If-Match；写盘后回读新 rev。

---

## DEC-31：D39: 已由 D40 取消。

**已由 D40 取消。** 旧口径：`meta.pinned` 挡 keep-N。清理改按环境整组后不再需要 pin。

---

## DEC-32：series_relation 读回测曲线经 Facade

**采用：** `Strategy.load_sim_series_points` + `contracts.StrategySimLoadError`；实现在 `core/services/sim_series.py`。  
**理由：** 跨模块勿 deep-import `ArtifactStore` / artifacts consts；0.x 不留兼容深路径。

## DEC-33：双轴时钟（trade_date vs point）

**采用：** `helpers.trade_date.trade_date_of`；Investment 的 T+N / holding / pending 只认交易日；executor `open_dates` 来自 Calendar，**不是** `timeline.points`。  
**理由：** 亚日 tick 不能把分钟点数当成持有天数。AsOfSlice 时间戳与 session 生成轴另算。

## DEC-34：FillMatcher；暂缓 TickContext

**采用：** `services.fill_matcher.FillMatcher` / `DefaultFillMatcher`；Investment 经 `fill_matcher` 取报价，滑点与涨跌停仍在 Investment。`next_open` = 下一根 timeline bar open。  
**不采用（本波）：** 另造 `TickContext` 载荷；BE `TickFn(ctx, point, index)` 保留。需要更多 tick 元数据时再扩 `JobContext.init` / hooks，而非先堆 Context 类型。  
**理由：** 成交可覆写与驱动壳解耦；Context 过早抽象收益低。

## DEC-35：三旋钮 — bar_interval 建轴，base 读 bar

**采用：** `simulation.execution.bar_interval`（默认 `1d`）经 `helpers.run_timeline.resolve_run_timeline` → `Timeline.from_session_bars`；enum/scanner/price 跑 BE 时传入 `timeline=`。`data.base.data_key` 只决定读哪路 K（演示如 `stock.kline.1h`，表可空），**不**推导推进轴。  
**理由：** 同频是惯例但可错配（警告）；避免 base 偷时钟。

**补（取数）：** 成交回放 / DM `default_load_bars` **只**按 `data.base.data_key` 发契约；禁止 `bar_interval` → 内置 `DATA_KEY` 反推（曾导致未知亚日静默落日 K）。`bar_interval` 校验改为形态 `Nm|Nh|Nd`（正整数），不再白名单锁死 `1h`。自定义周期：用户契约 + 同频 `data.base` + 合法 interval；系统仅保留演示 `stock.kline.1h`。

**补（轴类型）：** 日历 vs 亚日窗界读契约 `meta.base_time_field`（`date` → 日历；`bar_time` → 亚日戳），**禁止**靠 key 后缀（`.daily` / `.1h`）猜测——`user.foo.daily` 仍可声明 `bar_time`。

## DEC-36：扫描默认档看身份，严格只看数据，演示不越过假定截止日

**是什么：** 机会扫描只有演示和严格两档。身份只决定不指定档位时的默认，以及「变成 pro」时要不要清掉 `data.json` 的假定截止日。这一天能不能严格扫描，只看本地数据够不够。三个入口（扫描页、命令行、助手）读同一份判断。

**为什么选它：** 开源和自带数据的人在数据对齐后必须能严格扫描。官网演示包的人默认演示，但不能靠身份把严格锁死。假定截止日若还在，演示结果必须和设置里的那一天一致，不能扫到更后面。

**放弃了什么：**

- 用会员档 `sync_access == demo` 把人锁进演示，拿不到档位就改走严格。
- 三个入口各写一套默认（页面写死演示、命令行写死严格、助手按会员档锁死）。
- 严格只比「日 K 全表最大日期 = 真实交易日」。
- 数据没对齐时助手直接去更新。
- 只要当前是 pro 就每次读取都清掉假定截止日（会清掉用户事后手填的日期）。
- 降级时把假定截止日写回数据包终点。
- 演示扫描无视假定截止日，数据比设置新时仍扫更后面的日子。

**规则：**

身份与默认档：

| 当时身份 | 不指定档位时的默认 | 严格能否打开 |
|----------|-------------------|--------------|
| pro | 严格 | 数据满足就能 |
| 没有账号、未注册、注册普通、档位取不到 | 演示 | 数据满足就能 |

没有日 K 时，扫描和回测都拒绝，助手里的策略作业也不启动。说明同一句：本地没有日 K 线，扫描和回测都无法进行。

严格满足（与身份无关，三件同时成立）：

1. 真实世界的上一完整交易日能解析出来。
2. 本地交易日历覆盖这一天，且这一天是开市日。
3. 这一天有行情的股票数达到上一开市日的八成（`_STRICT_COVERAGE = 0.8`）。停牌可以少一些；只更新少数股票不算满足。没有更早的开市日可比较时，不套这成数，只要这一天有行情。

数据不满足时：拒绝这一次严格扫描，说明原因和下一步。pro 再问要不要现在更新数据，同意才更新。不是 pro 时说明官方更新不会接受这次请求，可以改演示，或用自己的数据源补到真实交易日。自己仍能把数据更新到真实交易日的人，降级后严格也不会因此失效。

演示扫描日：

- 假定截止日还在：不超过这一天。行情没到，就用不晚于它的最后完整数据日。文案写明这一点。
- 假定截止日为空：用最后有行情的交易日，可以晚于原来的演示包终点。不要把这一天叫做假定截止日。

`assumed_latest_completed_trading_date` 仍是回测和标签的系统终点（见 [DATA_JSON.md](../../../infra/project_context/docs/DATA_JSON.md)）。它不决定数据更新截止。

变成 pro（含降级后再变成 pro，每次都算一次）：

- 只在「不是 pro → pro」这一下清掉假定截止日，并放开按真实日历探测最新交易日。
- 已经是 pro 之后，用户再手填的日期保留，直到下一次重新变成 pro。
- 清掉后直接说明，带上被清掉的日期：扫描和回测会按真实交易日；要固定在某一天就到设置里重填。不先弹需要用户自己判断术语的确认框。
- 默认档改为严格。数据还没更新到真实交易日时，这一次严格拒绝，演示仍用最后有行情的那天。

降级：不改 `data.json`。官方数据第二天起更新不了时，严格会因数据不足拒绝；演示用最后有行情的交易日。

导入演示包或会员包：对方已经是 pro 时，不要把数据包终点写回假定截止日。不是 pro 且该字段仍为空时，仍可按数据包终点补上。

```mermaid
flowchart TD
  start[请求扫描] --> has{本地日K有没有交易日}
  has -->|没有| stop[两档都拒绝]
  has -->|有| who{这次用哪一档}
  who -->|用户指定| chosen[用指定档]
  who -->|未指定| ident{是不是 pro}
  ident -->|是| strictDefault[默认严格]
  ident -->|否或档位取不到| demoDefault[默认演示]
  strictDefault --> strictAsk{数据满足严格}
  chosen -->|严格| strictAsk
  chosen -->|演示| demoDay[演示日]
  demoDefault --> demoDay
  strictAsk -->|满足| strictRun[按真实交易日扫描]
  strictAsk -->|不满足| refuse[拒绝并说明]
  refuse -->|pro| askRenew[询问是否现在更新]
  refuse -->|不是 pro| offerDemo[可改演示或自有数据源]
  demoDay --> pin{假定截止日还在}
  pin -->|在| cap[不晚于截止日的最后完整数据日]
  pin -->|空| lastBar[最后有行情的交易日]
```

**影响：** 扫描页、命令行（`--demo` / `--strict`，都不写则用默认档）、助手读 `Strategy.scan_default_demo` 与 `Strategy.scan_block_reason`。会员升级、降级和导入数据包改的是假定截止日与默认档，不另写一套能否严格的判断。

**已接上：** 没有日 K 两档都拒绝；严格三条件；默认档；演示日按假定截止日截断，为空则用最后有行情的交易日；变成 pro 时清一次截止日并提示；pro 再导入不写回终点；严格被拒时 pro 询问是否更新，非 pro 说明官方更新不会接受。降级不改 `data.json`。

---

## DEC-37：全局时间序列按当天截断

**是什么：** 策略声明的全局 `time_series`（如 `macro.lpr`）先限制在回测区间里，再在每个时钟点只保留当天及以前的行。股票列表、交易日历这类不是该声明的时间序列，整段注入。

**为什么选它：** `Records.field()` 读的是序列最后一行。全局数据若整段进入钩子，历史时点会读到回测末端甚至数据末端的值。逐股 K 线已经 `until(as_of)`，全局时序必须同一口径。

**放弃了什么：** 在钩子里改 `field()` 去猜“哪一行是当天”。截断放在合并前，最后一行自然就是截至当天的最新值。

**影响：** 机会盘点（逐股 / 切片）和扫描在组 `Records` 时走 worker 内的 `GlobalPitCursor`。每个进程一把前向游标，同一个 `as_of` 所有股票共用一份列表。不把全局序列挂到逐股契约的 cursor 上：共享内存里已经是普通列表，而且同一天不能按股票把游标往前推。

---

## DEC-38：组合同一天先卖后买，部分卖出不释放名额

**是什么：** 选仓和账户回放对同一天的事件都先处理卖出。名额按剩余仓位算：`exit_ratio` 累加，未满 1 仍占着这只股票；只有清空才把名额让给下一只。

**为什么选它：** 选仓原先先卖后买，回放却把买入排在前面，同一天换仓时选中的买单会被名额或现金静默丢掉。A 股卖出所得当天可以再买。部分止盈若一看到卖出就释放名额，选仓会多接一只，账户层却仍持有剩余股数。

**影响：** `PortfolioPipeline.build_events` 的排序、`EnterSelection.apply`、日频盯市重放成交的顺序。

---

## DEC-39：期末持仓盯市，不记成成交

**是什么：** 样本结束时，已经进场的仓位保持开放，资金曲线按最后可得收盘价盯市。不写一笔 `simulate_end` 卖出，因此不进胜率、盈亏比和换手。还没进场的单子仍按 `no_next_tick`：默认放弃；`use_last_close` 只按信号日收盘价进场，同一天不再平掉。

**为什么选它：** 用时间轴最后一天配一根更早的 K 线去强平，会变成「新日期、旧价格、假装能成交」，并抬高尾部收益。部分卖出若把持有窗口收到卖出日，剩余股数会停在旧价上。

**放弃了什么：** 默认在回测最后一天强制平仓并计入胜率。显式调用 `settle` 仍可用，成交日取那根 K 线自己的日期；`simulate_end` 不进胜率。

**影响：** 机会盘点 `finalize`、价格回测胜率分母、投资模拟日频盯市窗口。

---

## DEC-40：Kelly 样本不跨股票，持有交易日数开市日

**是什么：** Kelly 已平仓样本的键是「股票 + 机会号」。价格回测的 `holding_days` 仍是自然日；`holding_trading_days` 是入场日到出场日之间的开市日（含两端）。按交易日年化用后者做分母，一年按 250 个开市日，不再用 `250/365` 去估。

**为什么选它：** 机会号在每只股票内部从 1 递增。只按机会号分组会把不同股票并成一笔，胜率和盈亏比都错。自然日抄进交易日字段后，周五到周一会被当成 3 个交易日。

**影响：** `index_closed_rois`、价格回测行上的 `holding_trading_days`、`annual_return_in_trading_days`。没有交易日历时交易日持有长度为 0，年化交易日收益留空，不拿自然日冒充。

---

## DEC-41：回撤持续看到收回前高；区间股票池是可选项

**是什么：** `max_drawdown_duration_days` 从跌破前高算到净值重新回到那个前高。还没收回的一段也算进去。回测股票池可以写 `data.stock_list_filter.period = pit`，只保留回测区间里曾经上市的股票。不写这个键时，股票池仍是全市场。扫描仍按扫描日的在市清单，不读这个键。

**为什么选它：** 回撤低于 0.5% 就清零，会把还没回到前高的日子当成已经恢复。`list_status=L` 用的是今天的上市状态。区间在市是另一件事，只能显式打开，不能改默认，也不能改扫描。

**影响：** 投资模拟的最大回撤持续天数；`SampleListResolver` 在 `period=pit` 时与 `stock.list` 的区间查询取交。

---

## DEC-42：期末未平仓单独成块，不进成绩

**是什么：** 已平仓才进胜率、平均收益率、持有天数、盈亏结构和年化。`max_holding` 算已平仓。样本边界（`simulate_end`、`enumeration_end`、`backtest_end`）不算。期末仍持有的仓位写盯市快照（日期、价格、剩余份额、盯市盈亏、已持有天数），不写退出日。三份报告在总成绩下面各有一块「期末未平仓」。投资模拟的总资产和总收益率仍含这笔盯市，并写明含未实现。

**为什么选它：** 未完成回答的是期末账上还剩什么。把它除进每笔平均盈利，或把没有退出日的天数算进平均持续，会把截断写成成绩。

**影响：** 价格回测 `overall_report` 去掉重复的 `total_unfinished_investments`，每笔平均盈利只除已平仓。机会盘点平均持续天数只统计有退出日的机会。命令行和助手在成绩后单独说未平仓，不写进胜率。

---

## DEC-43：比例止损止盈按档位或跳空开盘成交

**是什么：** 比例止损、止盈、保护性止损、动态止损在当天能卖时，开盘还在档位内侧且最高或最低穿过档位，按档位价成交；开盘已经跳过或贴住档位，按开盘价成交。然后再套 `exit_bps`（默认 0）。保护性和动态止损的触发改看当天最低价。到期、强平、退市和 `custom` 阶段仍用 `exit_price`。同一根 K 线两边都打到时，仍按 `target_check_order`，默认先止损。

**为什么选它：** 盯盘的人在档位附近卖掉。按收盘记账会把打到止损又拉回的一天记轻，把摸到止盈又吐回的一天记亏。日线已有开高低收，不需要分钟线。

**放弃了什么：** 比例目标不再跟随 `exit_price=close` 或 `next_open`。滑点不写进成交模板。

**影响：** `Investment` 出场报价；收益率仍是后复权成交价对后复权入场价。

---

## DEC-44：部分卖出的最后一笔不按全仓卖

**是什么：** 资金层卖出股数只看 `exit_ratio`。比例不少于 1，或计划卖出已经不少于剩余股数，才卖光。不足一手的零股仍由申报规则一次卖完。年化的收益率和持有天数用同一批已平仓记录。全局时序游标在装入时按时间升序。前复权档位价在两档后复权价差得开、且比例不一致时才插值，否则用单点比例；未复权优先除以当日复权因子。

**为什么选它：** 期末不再强平之后，只止盈一次的机会没有后续卖出。把它当成「最后一笔所以全卖」，账户会清空，选仓却还占着名额。年化若用全部已平仓的收益率、却只用有持有天数的那一部分做分母，同日平仓或缺少日历会把年化放大。

**影响：** `AllocationStrategy.size_sell_shares`、决策者卖出、价格回测年化、`GlobalPitCursor`、档位价换层。`holding_days` 与 `holding_trading_days` 的数字不改：前者是自然日相减，后者含两端开市日。持仓仍够一手、但这次比例取整后不足一手时不成交，并单独记成 `below_min_lot`，不向上凑成一手。

---

## DEC-45：股票 K 线回测按市场加载 ST 与停牌时段

**是什么：** `stock.kline.*` 回测的旁路数据按策略市场的 `risk_tags` 注入。市场取 `settings.market_id`，未写时用已挂载市场，再否则用默认市场。未挂载市场规则时仍然注入。

**为什么选它：** 机会盘点在挂载市场规则之前就会分组数据声明。原先未挂载就跳过注入，ST 与停牌时段没有进入回测，风险控制和当日涨跌停幅度都看不到这些状态。

**影响：** `StrategyDataResolver` 的声明分组。K 线、复权因子和 ST 时段的数据结构不变。已有模拟结果的指纹不含这次装载变化，要重新模拟才会按 ST 状态重算。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
