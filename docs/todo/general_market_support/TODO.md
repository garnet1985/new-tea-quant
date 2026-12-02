# General Market Support — Todo

## 目标（已对齐）

回测引擎通过引入不同的 **market profile** 及其交易 rule，适应不同 market。  
框架：给我数据 + 规则 → 按规则回测；不内置某市场行情。

## 当前详细计划：先规则调研，再定 MP（仅股票）

**范围：股票类 only（A / 港 / 美）。** 期货、期权、基金等合约/产品类 **另轨，不揉进本轮 MP。**

**规则调研（A/B/C）已完成草稿**（详见 [market_rules_research/README.md](./market_rules_research/README.md)）：

1. **收集** 股票三市规则 → Phase A 文档  
2. **抽取股票共性** → [COMMON_RULES.md](./market_rules_research/COMMON_RULES.md) + [examples/](./market_rules_research/examples/)  
3. **MP 怎么改** → [MP_DESIGN.md](./market_rules_research/MP_DESIGN.md)

**Wave 1–3 + 硬切收口完成：** [`modules.market_rules`](../../core/modules/market_rules/) 取代并删除 `market_profile`；strategy / BFF 走 `MarketRules.mount` + `current()` / `resolve_*`。  
**规则消费：** 费率 / 年化天数 / RF 键 / 日历键 / 盈亏色均问 MR；生产路径禁止偷 `china_a_stock`/`SSE`/`252`/`macro.shibor` 静默默认。  
**日历读路径：** CalendarService / trade.calendar / Timeline / agent `trading_calendar` 空 market → `MarketRules.resolve_calendar_market_id()`（表列 default=SSE 仅 A 股 pack 入库）。  
**手数 Layer-2 起步：** `instrument_maps.lot`（overrides + `source=data`→`stock.list.board_lot`）；港股 JSON 已挂；pack 填 `board_lot` 后逐票生效，未填回退 default 100。  
**内置目录：** `china_a_stock`（默认）/ `hong_kong` / `japan_stock` / `korea_stock` / `us_stock` / `australia_stock` / `uk_stock` / `germany_stock`；userspace 可覆盖或新增。  
**UI：** 策略页无市场规则与费用编辑；系统「设置 → 数据范围」选 `default_market_id` + 只读 `fee_components`。  
**合并 SSOT：** PC `merge_market_rules_dicts` 委托 `market_rules.core.merge`。
## 四层改造

| 层 | 内容 | 和前后层的差别 |
|----|------|----------------|
| **1. 引擎 general 化** | 抽出**已有**的特定交易规则 → MP 接口；strategy/BE 只调接口 | **抽取**，行为对齐现状（A 股零回归） |
| **2. 扩展 MP** | 增加**新的**可交易性 API / 规则能力，让更多市场股票制度能表达 | **扩展**，不是再搬一遍已有硬编码 |
| **3. 引擎能力加深** | 更细时间粒度、状态（如交易日）、可覆写撮合 | 时钟与执行模型，不是再堆市场 if |
| **4. 输出层** | UI 等（选 profile、展示、timeframe…） | 不挡 1～3；可后置并行 |

数据 pack（A/港/美各一套）仍在 **userspace**，不是这四层之一；引擎只要求列表/分类/K 线等 **固定 schema**（见下）。

### 对数据的薄硬约定（只有引擎自己啃的才定 schema）

判据：**core（strategy/BE）是否按字段名消费**。是 → 固定 schema；否、只 forward 给钩子 → 结构可松散甚至完全不同。

**必须定 schema（就这三类）：**

| 数据 | 为何必须同名同形 |
|------|------------------|
| **股票列表** | 引擎里有选股/过滤股票池；filter 认固定字段与维度 |
| **股票分类**（行业等维表/映射） | 同上，过滤函数按分类字段筛池 |
| **股票 K 线** | Timeline 推进；止盈止损/成交读 `open/high/low/close`（及常用 `vol`/`pre_close`）等固定名 |

**不必定死 schema：** LPR、公司财务、资金流、宏观、自定义 required 等——管线只是加载后 **转发给** `is_opportunity` 等钩子，策略自己解释形状；换市场可以完全不同。

**附带：** 交易日历仍被 BE 当开市日序列用，属于时钟基础设施（和「过滤/撮合字段」不是同一类，但多市场时 `market` + 开市标记仍要稳定）。ST 等市场扩展继续勿写进 core 必选自动注入。

## 分层验收（简）

- **1：** core 无市场 if；规则走 MP；A 股行为不变。  
- **2：** 新规则 API 能表达美/港等常见股票制度（探针驱动）。  
- **3：** 亚日回放 + 状态含交易日 + FillMatcher 可覆写；日线仍是特例。  
- **4：** 输出层能选/展示不同 profile 与时间粒度。

**注意两点（不推翻结构）：**  
① 第 1 层的「引擎」含 strategy + BE（规则硬编码两边都有）。  
② 第 4 层可后置；数据 pack 始终 userspace。

### 杠杆（待定，建议先不加进主线）

融资融券 / margin / 保证金倍率等：**属于交易规则与资金约束**，形态上适合进 **第 2 层 MP 扩展**（再加组合侧 buying power），不是第 1 层抽取对象（当前引擎基本是现金多头）。

| | |
|--|--|
| **适合以后加** | 美/港要严肃做空或融资；或产品明确要 margin 回测 |
| **现在先不加** | 会拖进利息、强平、担保比例、券源——第 1～3 层还没稳时 ROI 差 |
| **若加** | MP 提供「是否允许 / 上限 / 计息钩子」；账户级杠杆倍数也可放策略 simulation，与「市场能不能做」分开 |

**结论：** 记在第 2 层候选清单即可，**不升格为第五层，也不并进第 1/3 层主线。**

---

## 可交易性 API 盘点（相对 A / 美 / 港）

图例：✅ 已有 · ❌ 缺失（应收进 MP）· △ 有一部分 / stub 不准 · — 该市场不适用或可简化

### A. 已有（`MarketBaseRules`）

| API 能力 | A 股 | 美股 | 港股 | 说明 |
|----------|:----:|:----:|:----:|------|
| 涨跌幅 / 涨跌停价 / 贴板判断 | ✅ | ✅（ratio=0 关闭） | ✅（关闭） | 美/港用「无涨跌停」覆写即可 |
| 手数 min/step、按票 matching | ✅ | ✅（1 股） | △ | 港已接 `instrument_maps.lot`；缺 `board_lot` 数据时仍回退 100 |
| 卖出零股一次清完 | ✅ | ✅ | △ | 同上，依赖 lot 解析 |
| 卖出限制 / `is_allowed_to_sell` | ✅ T+1 | △ stub 当日可卖 | △ stub 当日可卖 | 应对齐 `sell_restriction_t_plus`（非交收） |
| `pnl_color_rule` | △ 现 `pnl_polarity` cn | △ intl | △ intl | 迁 `red_up` / `green_up` |

### B. 第 1 层必补（抽取；详见 [MP_DESIGN.md](./market_rules_research/MP_DESIGN.md)）

| API | A | 美 | 港 | 配置 |
|-----|---|----|----|------|
| `calendar_market_id()` | SSE | NYSE | HKEX | `meta.calendar` |
| `fee_components()` / fee schema | 佣金+卖印花税… | 可配佣金/SEC | 双边印花税+… | `costs.fee_components` |
| `risk_free_key()` | SHIBOR | SOFR… | HIBOR… | `meta.risk_free_key` |
| `trading_days_per_year()` | ~242 | ~252 | ~247 | meta |
| `known_risk_tags()` | st / star_st / … | halt 等或空 | halt 等或空 | `risk_tags[].id` |
| `pnl_color_rule()` | red_up | green_up | green_up | meta |
| 卖出限制语义澄清 | 1 | 0 | 0 | `trading.sell_restriction_t_plus` |
| 引擎勿偷默认 `china_a_stock` | ✅ | ✅ | ✅ | — |

日线成交三市可先共用；**第 1 层不扩 fill API**。Settings 迁 `boards` + `risk_tags`（A 零回归）。

### C. 第 2 层扩展（港/美日线可信；MP_DESIGN §第 2 层）

| API | A | 美 | 港 | 配置 |
|-----|---|----|----|------|
| `currency()` | CNY | USD | HKD | meta |
| `allow_short()` | false | true | true | trading |
| 每股 lot / `instrument_maps` | rules_only | 可选 | **data 必须** | instrument_maps.lot |
| `tick_size(price)` / `table_id` | size 0.01 | size 0.01 | **hk_spread** | tick rule |
| 贴板开平默认 | 要 | — | — | amplitude 门闸字段 |
| `is_tradable` / halt | 停牌 | halt | 停牌 | risk_tags + tradable |
| IPO 无涨跌停窗口 | 要 | — | — | ipo_no_limit + data_period |
| 可选交收说明 | — | T+1 | T+2 | settlement_t_plus（不驱动卖出） |
| `min_notional` | 少用 | 少用 | 偶发 | 低优先 |

杠杆/保证金仍为候选，不升格本层必做。

### D. 期权 / 期货？（目标先放入、实现另轨）

现有 `commodity_future` stub **只有** 涨跌幅前缀 + 1 手，**远不够**。期权无 profile。

衍生品相对权益 **多出来、且不能硬塞进当前股票 API** 的典型能力：

| 能力 | 期货 | 期权 | 建议 |
|------|:----:|:----:|------|
| 合约乘数 / 合约规模 | 需要 | 需要 | 新 API 族，勿复用 `lot` 语义硬撑 |
| 保证金 / 盯市 | 需要 | 需要 | 组合引擎另一条路径 |
| 到期日 / 行权 / 交割 | 需要 | 需要 | |
| 主力连续 / 换月 | 需要 | — | 数据+规则 |
| 权利金 vs 期货价格 | — | 需要 | |
| 夜盘 session | 常见 | 视品种 | 偏日历/session，接近分钟议题 |

**建议：** 目标文档里承认「未来要覆盖期权期货」，但 **第一步～第二步只闭环 A/美/港股票日线**；衍生品开独立 todo（例如 `docs/todo/derivatives_market_support/`），避免把 `MarketBaseRules` 股票接口撑变形。

---

## 第 1 层 Todo（代码；API 已由 MP_DESIGN 定稿）

- [x] **定第 1 层可交易性 API**（上表 B + MP_DESIGN）  
- [x] **填齐 profile settings**（现 JSON 形状：meta/trading/amplitude_limit/lot_size/costs/risk_tags；内置多市场）  
- [x] **改 strategy / BE 调用方**：去 SSE / 印花税默认 / SHIBOR·252 等偷默认  
- [x] **规则路径可切 market_id**（A 股行为对齐；港美等可无真实行情）

## 验收（第 1 层）

1. A 股日线行为与改前一致。  
2. 只切 `market_id`，日历 id / 费用 / RF / 风险标签 / pnl_color_rule 跟随，无市场 if。

## 第 2 层 Todo（第 1 层后）

- [x] `currency` / `allow_short`（已在 MarketRuleset）  
- [x] `instrument_maps.lot` API + 港 JSON / demo overrides；`stock.list.board_lot` 列（nullable）  
- [x] `tick_size` / 价位带；`is_tradable` + `demo_periods`；IPO `as_of_date` 关幅度；`min_notional`；日股 `absolute_bands`  
- [x] 引擎日线消费 L2：Investment 开平仓 `is_tradable` + `as_of_date` 贴板 + tick 取整；贴板默认 settings 覆盖 MR；allocation `min_notional`；scanner/deferred_exit 跟 `as_of`  
- [x] 默认 `period_provider`：IPO 由 `list_date`+开市日推导；halt 读 `sys_data_stock_halt_periods`（userspace `demo_periods` 可叠加）  
- [x] 真实 `stock.halt_periods` 表/契约接入默认 provider（爬取/填表另轨）  
- 期权期货不进本步。  
- **第 3 层（亚日）另开。**

---

## 第三步：如何变成小于日线交易？

**一句话：循环仍按 bar/tick 走；状态里要能拿到「当前交易日」**（以及开市日序列），T+N / 持有天数按日算，不要按分钟点数算。

不是双层循环。日线时 point 本身就是日；分钟时 point 是分钟，但 context/investment 状态要带 `trade_date`（或等价字段）。

今天的坑：很多地方把 timeline points 直接当「开市日列表」用；升到分钟后会把「持有 2 个交易日」数成几百根分钟。

### 3.1 要改什么

**1) Session / 日历（生成两轴）**

- MP 或 Calendar 侧提供 session 模板（开收盘、午休；半日市）。
- 由 session + bar 周期（1m/5m…）生成 **tick 点列**；开市日列表仍走现有 `load_open_dates`。
- 关键：`calendar_service.py`、`market_id` session 面、`Timeline.from_calendar_window` 旁增 `from_session_bars`（或等价）。

**2) BE Timeline 循环**

- `drive` / `on_tick(ctx, point, index)` **可保留**——循环本身与点粒度无关。
- 改的是 **points 内容**（分钟戳）与 consumers 解释；`kind=clock` 真正用起来。
- Slice 窗口不能再按「分钟点数」当「交易日数」切块（内存会爆）→ 按交易日或时间跨度切。
- 关键：`backtest_engine/core/timeline/timeline.py`、`schedule/slice_based/*`。

**3) 可覆写撮合 `FillMatcher`（你说的可复写函数）**

- 现状：成交写死在 `Investment._resolve_entry_price` / `_resolve_exit_price`（`next_open` / `touch` / OHLC…）。
- MP 里的 `MatchingService` 是 **标的 ID 前缀匹配**，不是订单撮合——**不要复用这名字做 fill**。
- 抽出协议，例如：`can_enter` / `enter_price` / `can_exit` / `exit_price` / `defer_to_next_tick`；默认实现 = 现有日线逻辑。
- 策略或 MP 可挂自定义 matcher；`next_open` 在亚日下 = **下一根 timeline bar 的 open**，不是「下一自然交易日」（除非轴仍是日）。
- 滑点 / 涨跌停门闸 / 流动性可留在 matcher 之后（现有链路）。
- 关键：`investment/investment.py`、`tradability.py` 配置挂载点。

**4) 数据面（第三步配套，否则无 bar 可跑）**

- K 线 PK 今日 `(id, term, date)` 且 `date` 仅 8 位 → 需 bar 时间（datetime 或更长戳）+ `term=1min` 等。
- Contract 增加分钟 key；`AsOfSlice` 按时间戳对齐，不再只比 `YYYYMMDD`。
- 关键：`stock_klines/schema.py`、`data_keys.py`、`as_of_slice.py`。

**5) Strategy 语义对齐**

- T+N / holding / pending_wait：**只数交易日轴**，从 tick 映射出 `trade_date` 再算。
- 退市、到期等按交易日，勿用分钟字符串直接比。
- 止盈止损按每根 bar 的 high/low 自然扩展。

**6) 组合日报（可先不动）**

- 日终 MTM + √252 可继续按 **交易日** 出账户报表；不必第一步就做分钟权益曲线。
- 若以后要日内权益，另开 `periods_per_year`（跟 bar 频率），勿把分钟收益直接 √252。

### 3.2 什么可以先不动

- BE `TickFn` / `drive` 调度壳、InvestmentTracker「先出后进再开」顺序。
- MP 的 lot / 涨跌停 / T+N **API 形状**（输入改为交易日计数即可）。
- 日线作为 `bar_interval=1d` 的特例：同一套 Timeline + 默认 FillMatcher，回归路径清晰。

### 3.0 设计拍板（五问）

- **亚日 K 存储：** 日/周/月仍 `sys_data_stock_klines`；亚日独立表 `sys_data_stock_intraday_klines`（`bar_time` YYYYMMDDHHMM）+ 契约如 `stock.kline.8h`  
- **三旋钮：** Calendar→交易日轴；`bar_interval`+session→tick 轴；`settings.data.base`→读哪路 bar（base 不偷驱动轴）  
- **Job 切分：** 仍按开市日（`slice_open_days`），不按分钟根数  
- **状态：** 不拆两套 Investment；日级字段 + tick 级 `point`  
- **Callbacks：** Wave-1/2 保持 `TickFn(ctx,point,index)`；`open_dates` 进 init / 助手  
- **Lab 数据：** 独立/可重建 DuckDB（约 50 股×1 年×合成 8h）；不覆盖生产语义；脚本 `scripts/rebuild_intraday_lab_db.py`  
- **分支：** `feature/intraday-support`（不与 MR 收口长期混堆）

### 3.3 第三步 Todo

- [x] Lab：50 股 × 2025 × 日 K + 合成 8h（`sys_data_stock_intraday_klines`）；可选灌 MySQL `ntq-intraday`  
- [x] Wave-1：`trade_date_of`；Investment 日计数投影；executor `open_dates`←日历（≠`timeline.points`）  
- [x] Wave-1b：`session` JSON + `session_bars` + `Timeline.from_session_bars`（`1d`/`8h`；A 股对齐 lab 0930/1500）  
- [x] slice 在 clock 轴上按开市日切窗（确认 planner 不按分钟点数当「天数」）  
- [x] 亚日契约 `stock.kline.8h` + AsOfSlice 时间戳  
- [x] 抽出 `FillMatcher`；评估 TickContext（暂缓，保留 TickFn；见 DEC-34） 
- [x] 日线回归 + 8h smoke  
- [x] `bar_interval` 建轴 + `data.base` 读 bar（三旋钮接线；DEC-35）  
- [x] lab 8h 装载 smoke（`scripts/smoke_intraday_8h.py` / 可选 pytest）  
- [x] lab 策略 `lab/random_3pct`：se / sim 整链；price 层认 8h term + bar_time 轴  
- [x] `sys_cache_kv` 旧库补 UNIQUE(key)（ON CONFLICT 噪音）  

### 3.3b 决策者模式（另开一轮，勿顺手糊）

- [x] **停顿口径拍板**：仍「有事件才停」；事件最小间隔 = 该 version 的 `bar_interval`（可为 8h），不锁死 ≥1 日（见 `DECISION_MAKER.md` §3.3）  
- [x] **落地（引擎）**：`asof_stats` / `info` / 持仓点价 / 持有跨度跟事件戳；`default_load_bars` 认 `bar_interval`；`format_date` 支持 12 位  
- [x] 单策略 `sd` 在 clock 轴上的 smoke（`random_3pct` v2 8h；首停已是 `…HHMM`）  
- [x] **UI audit（后置细节）**：日历事件展示、推进按钮文案（「下一日」→「下一事件」等）、as-of 标签、持仓点价文案等——亚日事件轴落地后再扫 BFF/前端（`formatCalendarDate`/`calendarDayKey` 认 12 位；月历按日历日合并；BFF candles 认 `bar_time`；ST date 下取整）  

### 3.3c 价格层去噪 / 持有日数

口径：`opportunity_merge_gap` = **base 轴 bar 步**（默认 N=1；8h 上墙钟更紧，属预期；见 `PRICE_REPLAY.md`）。

- [x] `opportunity_axis_gap`：12 位戳无轴 → `None`（禁 `diff_days` 冒充）；仅双端 8 位日才日历回退  
- [x] 文档写清 N=bar 步、默认不按 `bar_interval` 改默认值  
- [x] `holding_days`：`trade_date_of` 投影后再算自然日跨度  
- [x] 单测：8h 轴相邻合并 / 无轴双留 / holding 投影  


### 3.4 第三步明确不做（除非另开）

- Tick/L2 真实队列撮合、集合竞价精细模拟  
- 期权期货合约生命周期  
- Agent/UI timeframe 全量（可后置最小 timeframe 选择）  
- 用 lab 覆盖默认生产库长期策略；真实行情爬分钟线  

---

## 三步做完后还缺什么？

三步 = 引擎规则与时钟。UI / Agent / 衍生品 / 实盘等仍后置。

**数据本身不由框架提供**（A 一套、港一套、美一套，都在 userspace）。框架要做的是：让「数据 pack」能挂上来且引擎读得懂。

### 应用数据如何在框架内「够用」

已有分工（保持）：

```text
userspace  Provider/Handler/mapping  →  写入 sys_* / cust_*
core       tables + DataManager + data_contract loader  →  策略 issue(key)
market_id  只管交易规则，不负责拉行情
```

每个市场 = 一个 **userspace data pack**（handlers + 填哪些表 + 可选 config），不是改 core 内置一套美股 SDK。

| Pack 至少要填满（日线权益最小集） | 对应契约 |
|----------------------------------|----------|
| 标的列表 | `stock.list`（或用户 key） |
| 日 K | `stock.kline.daily` |
| 交易日历行（带 `market=`） | `trade.calendar` |
| （可选）复权/停牌/行业… | 按市场需要，A 股才有 ST 等 |

**框架侧只需变「薄」的几件事（否则 pack 填了也跑歪）：**

1. **MP ↔ 数据声明**：profile 带 `calendar_market_id` + 最小 `required_contract_keys` / 可选 keys（A 才 auto-inject `stock.st_periods`）。  
   - [x] JSON `data.required_contract_keys` / `data.auto_inject_contract_keys`；`MarketRuleset.auto_inject_contract_keys()`；resolver 跟 mount（港/美不注入 ST）  
2. **ID 约定**：同一库多市场 → 代码命名空间不撞（如 `xxx.SZ` / `xxxx.HK` / `AAPL.US`）；策略 universe 按 profile/list 过滤，勿默认全表当 A 股。  
   - [x] lab 假 pack 用 `.HK` / `.US` 共存同一 DuckDB；本地策略 `userspace/strategies/lab/hk_smoke`（userspace 不进 git）用 `sampling.pool` 钉宇宙  
   - [x] 默认宇宙按 `data.universe_id_pattern` 过滤（`SampleListResolver` / scanner / enumerator 兜底；A=`\.(SH|SZ|BJ)$`，港=`\.HK$`，美=`\.US$`）  
3. **读路径跟 profile**：日历 `market=`、列表 filter；复权 **算法统一、schema 走 data_contract**，源字段差异只在 data_source/pack 入库映射。  
   - [x] 日历读路径已跟 `resolve_calendar_market_id`；假 pack 写 `HKEX`/`NYSE`  
   - [x] lab 假 pack 灌统一 `sys_data_adj_factor_events`（0700 假 2:1、AAPL 假派息因子；smoke 验 raw/qfq/hfq；不必为港美另开读路径）  
4. **Pack 注册留在 userspace**：`mapping.py` 增 handlers 即可；core 不内置 vendor。  
   - [x] 实验路径：`scripts/seed_lab_multi_market_pack.py` + `smoke_multi_market_pack.py`（真 handler 后置）  

**进度（2026-12-02）：** 宇宙过滤 + 假港美 adj + DM UI audit（事件点文案 / 12 位戳展示 / candles·ST 容错）已落地。真 pack handler 仍后置 userspace。  

**收工记录（2026-12-01）：** 亚日第三步 + DM 事件戳 + price merge 边角已推；多市场假 pack 灌库/冒烟/ST 注入门控已落地。


**框架不要做的：** 内置港美数据、vendor token、每市场复制一套 SW/宏观表。

**一句话：** 三套数据 = 三套（或叠加）userspace pack；框架保证 **表形状 + contract + 按 profile 选日历/宇宙/可选依赖**，不保证行情内容。

## 参考路径


- `core/modules/market_rules/`
- `core/modules/market_rules/core/market_ruleset.py`
- `core/modules/market_rules/markets/*.json`
- `core/modules/strategy/.../investment/investment.py`（现成交逻辑）
- `core/modules/backtest_engine/core/timeline/timeline.py`
- `core/tables/stock/stock_klines/schema.py`
