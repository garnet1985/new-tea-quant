# 股票共性规则配置（Phase B）

> **范围：仅股票（A / 港 / 美；欧/澳作轴校验）。**  
> 期货/期权等不进本表。  
> 前置：[china_a_stock.md](./china_a_stock.md) · [hong_kong.md](./hong_kong.md) · [us_stock.md](./us_stock.md)

## 配置大类（已对齐）

原先「元数据里塞基本交易规则」易混；现拆开：

| 大类 | 管什么 | 典型配置项（语义草稿） |
|------|--------|------------------------|
| **1. 元数据** | 市场身份、日历、报表/UI 上下文 | `id`/`name`/`description`/`location`/`currency`/`calendar`/`timezone`；`pnl_color_rule`（UI 涨跌色）；`trading_days_per_year`（年化）；`risk_free_key`（无风险利率数据键） |
| **2. 基本交易规则** | 整市场一层的交易约定 | `sell_restriction_t_plus`（**交易限制**，非交收）、`allow_short`；可选交收说明（不驱动卖出门闸） |
| **3. 品种 / 板块限制** | 按票或按板块变化的执行边界 | `amplitude`、`lot`、`tick`、可选 `min_notional` |
| **4. 费用与税费** | 税 + 佣金 + 征费 | `fee_components[]` |
| **5. 风险标记** | 异常/警示状态 | `risk_tags[]`：每条 `id` + `matching` + `rules`（命中后覆盖板块规则） |
**不放进本表：** FillMatcher / 亚日 session、杠杆全模型、数据 pack。

**切法要点：** 1 = 描述与计量上下文；2 = 整市场交易门闸；3 = 按标的匹配；4 = 成本；5 = 状态词表。

---

## 大类对照：A / 港 / 美

### 1. 元数据

| 项 | A | 港 | 美 |
|----|---|----|----|
| currency | CNY | HKD | USD |
| calendar | SSE（实践） | HKEX | NYSE 等 |
| pnl_color_rule（UI 涨跌色） | red_up | green_up | green_up |
| trading_days_per_year（年化） | ~242–252 | ~247 | ~252 |
| risk_free_key（RF 数据键） | SHIBOR 等 | HIBOR 等 | SOFR 等 |

### 2. 基本交易规则

| 项 | A | 港 | 美 |
|----|---|----|----|
| 当日买入可否卖出 | 否（限制 T+1） | 可 | 可 |
| 做空 | 融券受限，现金回测常关 | 可 | 可 |
| 交收周期（勿与上行混淆） | 另说 | 常 T+2 | 常 T+1 |

### 3. 品种 / 板块限制

| 项 | A | 港 | 美 |
|----|---|----|----|
| 涨跌停 | 有（分档） | 无 | 无（LULD 可简化） |
| 手数 | 100 整手等 | **每股 board lot** | 1 股 |
| tick | 常 0.01 | 价位表 | 常 0.01 |
| min_notional | — | — | —（澳校验） |

### 4. 费用与税费

| 项 | A | 港 | 美 |
|----|---|----|----|
| 印花税/交易税 | 卖方（常见 0.05%） | **双边** 0.1% 级 | 无 A/港式印花税；或有 SEC 等 |
| 佣金 | 双边 + 常有最低 | 券商定 | 常近 0，可配 |
| 其他征费 | 过户费等 | 交易费、征费等 | 可并入组件 |

→ 组件列表；须能表达买方税（如英股 SDRT）。

### 5. 风险标记

| 项 | A | 港 | 美 |
|----|---|----|----|
| 标签词表 | `st` / `star_st` 等 | 通常空 | halt 等或空 |
| 与幅度联动 | ST→5% | — | — |
| 注入方式 | profile 声明，勿写死自动 ST | 勿注入 A 股 ST | 同左 |

---

## 与现有 MP / 四层改造的映射（供 Phase C）

| 大类 | 现有 MP | 第 1 层（抽取） | 第 2 层（扩展） |
|------|---------|-----------------|-----------------|
| 1 元数据 | `pnl_color_rule`、meta 名 | `calendar_market_id`、currency、年化/RF | — |
| 2 基本交易规则 | T+N / `is_allowed_to_sell` | 澄清交易限制 vs 交收 | `allow_short` |
| 3 品种限制 | amplitude、lot | 调用方去硬编码 | per-id lot、tick 表、`min_notional` |
| 4 费用 | FeeCalculator | **抽进 MP** | 更细征费 |
| 5 风险标记 | default_risk 一点 | `known_risk_tags`；去强制 ST 注入 | halt 等 |

---

## 字段级草稿：1. 元数据

| 字段 | 要否 | 说明 |
|------|------|------|
| `id` | 要 | profile 主键，如 `china_a_stock`（机器用，可当稳定 key） |
| `name` | 要 | 展示名，如「中国A股」 |
| `description` | 要 | 说明 |
| `location` | 要 | **哪里的股票**（地区/市场归属），如 `CN` / `HK` / `US` 或 `China`——人读的归属，不是交易所 |
| `currency` | 要 | ISO 货币，如 CNY / HKD / USD |

**和 `location` 的区别（避免混成 alias）：**

- `location` = 这是哪一地的股票宇宙（归属）。  
- `id` = profile 技术主键（可以很长、稳定）。  
- 若还需要极短展示码，用 `location` 本身当 abbr 即可（CN/HK/US），**不必**再单独搞一层 market abbr，除非你想 `location` 写全名、另加 `location_code`。

**建议补上的（仍属元数据；不是 location 的别名）：**

| 字段 | 要否 | 说明 |
|------|------|------|
| `calendar` | **要** | 加载哪套开市日表的键（SSE / HKEX / NYSE…）。对应 `sys_data_trade_calendar.market`；表已是多 market 主键，缺的是数据行与调用方别写死 SSE |
| `timezone` | 建议有 | 该市场常用时区；日线弱依赖，亚日/展示用 |
| `pnl_color_rule` | **要** | UI 涨跌/盈亏配色：`red_up`=红涨绿跌（红赚绿亏），`green_up`=绿涨红跌 |
| `trading_days_per_year` | **要** | 一年按多少交易日做风险指标**年化**（如夏普 √N）；常见 ~252，随市场略不同 |
| `risk_free_key` | 建议有 | 无风险利率序列的数据契约键（算超额收益/夏普用），如 A 股隔夜 SHIBOR、美股 SOFR 类；指向数据而非内嵌数值 |
| `asset_class` | 可选 | 固定 `equity`，方便以后和其他资产大类并存 |

**不放进元数据：** `sell_restriction_t_plus`、`allow_short`、交收说明 → 「2. 基本交易规则」。

**示意结构：**

```yaml
meta:
  id: china_a_stock
  name: 中国A股
  description: ...
  location: CN                 # 哪里的股票（归属）
  currency: CNY                # 计价货币
  calendar: SSE                # 用哪套开市日数据（≠ location 别名）
  timezone: Asia/Shanghai      # 市场时区
  pnl_color_rule: red_up       # UI：red_up 红涨绿跌 / green_up 绿涨红跌
  trading_days_per_year: 242   # 年化用的一年交易日数
  risk_free_key: macro.shibor  # 无风险利率数据键（报表/夏普）；可后接真实序列
  # asset_class: equity        # 可选
```

---

## 字段级草稿：2. 基本交易规则

整市场一层的交易门闸（不按板块/个股 matching；那些进第 3 类）。

你想到的 **T+？** 要拆成两件事：

| 概念 | 字段建议 | 含义 | A / 港 / 美 |
|------|----------|------|-------------|
| **卖出限制（回测真正用的）** | `sell_restriction_t_plus` | 买入后要过几个**交易日**才允许卖该仓 | A=1；港=0；美=0 |
| **交收周期（可选，说明用）** | `settlement_t_plus` | 券/资交收几天；**不**驱动 `is_allowed_to_sell` | A 另说；港≈2；美≈1 |

只配一个含糊的 `t_plus` 容易把 A 股「不能当日卖」和美股「交收 T+1」搅在一起。

**除此之外建议还有：**

| 字段 | 要否 | 说明 |
|------|------|------|
| `allow_short` | **要** | 是否允许卖空/建立空头；A 股现金回测常 `false`，港美常 `true`（完整借券模型可后置） |
| `allow_day_trade` | 可选 | 是否允许日内回转；多数情况下与 `sell_restriction_t_plus==0` 等价，可省略以免重复 |

**不放进本类：** 涨跌停/手数/tick（第 3 类）；费用（第 4 类）；ST 词表（第 5 类）；杠杆保证金细节（后置）。

**示意结构：**

```yaml
trading:
  # 买入后几个交易日才可卖该标的（A 股习惯说的「T+1」在这里）
  sell_restriction_t_plus: 1
  # 可选：交收周期，仅文档/资金占用；不驱动卖出门闸
  # settlement_t_plus: 1
  allow_short: false
```

港美示例：`sell_restriction_t_plus: 0`，`allow_short: true`。

---

## 字段级草稿：3. 品种 / 板块限制

**是的：每个板块（或规则桶）= 一小段元数据 + 一套可匹配的执行规则。**  
引擎对某只股票：用 `matching` 命中一条（或默认），再套该条的涨跌停/手数等。

### 板块条目结构

| 块 | 字段 | 说明 |
|----|------|------|
| **元数据** | `key` | 板块/规则 id，如 `main_board`、`ke_chuang_ban` |
| | `description` | 说明 |
| **如何命中** | `matching` | 见下：至少支持 **id matching** / **code matching**；也可按风险标签命中 || **价格限制** | `amplitude` | 涨跌停比例；`0` 或关闭 = 无涨跌停（港美默认） |
| | `price_round_decimals` | 涨跌停价取整位数（可放默认层） |
| **数量 / lot** | `min_lot` / `lot_step` | 最小申报与步进 |
| | （港股） | 常无法用前缀表表达 → **数据驱动 board lot**（list 字段或旁表），板块默认可作 fallback |
| **买入规则** | 见下 | 多与 lot 绑定 |
| **卖出规则** | 见下 | A 股零股一次性卖出等 |
| **tick** | `tick` 或 `tick_table_id` | 固定 tick，或价位表（港/澳） |
| **可选** | `min_notional` | 最低名义金额（澳 parcel）；多数板块空 |
| **可选** | `max_order_qty` | 单笔上限；日线可后置 |

### Matching（boards / risk_tags 共用）

配置里显式写 `match_on`，避免引擎猜。常用取值：

| `match_on` | 条件字段 | 用途 |
|------------|----------|------|
| `id` | `start_with` / `ids` / … | 完整标的 id（如 `688001.SH`） |
| `code` | 同上 | 本地裸代码（如 `688001`） |
| `name_prefix` | `start_with` | 名称前缀（ST / *ST） |
| `data_period` | `data_key`（+ 可选字段约定） | **按数据时段命中**：停牌、halt、IPO 无涨跌停窗口等；当日/当前 bar 落在时段内才命中 |

```yaml
matching:
  match_on: id
  start_with: ["688"]

matching:
  match_on: name_prefix
  start_with: ["ST", "*ST"]

matching:
  match_on: data_period
  data_key: stock.halt_periods     # 或 stock.ipo_no_limit_periods 等契约键
  # 引擎：用 (instrument_id, trade_date/time) 查表；命中则本条 tag/entry 生效
```

`data_period` 依赖 userspace 数据；无表时勿注入对应 tag（profile 可声明，引擎不硬编码自动加载）。

### 风险标记放哪？

**第 5 类：`risk_tags[]` 条目（id + matching + rules）**，不要塞进第 2 类，也不要只留字符串列表。

| | |
|--|--|
| **第 2 类** | 整市场门闸（T+、做空） |
| **第 3 类 boards** | 按 id/code 的板块默认规则 |
| **第 5 类 risk_tags** | 异常状态条目；命中后 **override** 板块同名字段（见下优先级） |

### 优先级：ST 等 vs 板块规则

**要有优先级。** 例：创业板/科创板默认 ±20%，但该票若带 `st`/`star_st`，实际涨跌停应为 **±5%**，不能仍用 20%。

建议约定（二选一，Phase C 定一种）：

| 方案 | 做法 | 说明 |
|------|------|------|
| **A. 先板块后 risk_tags（推荐）** | 先 id/code 命中板块 → 再遍历 `risk_tags[]`，matching 命中则将其 `rules` **覆盖**同名字段 | 与「每条 tag 自带 rules」一致；ST→5% 自然成立 |
| **B. 统一列表 + priority** | 板块与 risk 混在一个大 rules 里靠 priority | 更灵活，但和「5 单独一类」不如 A 干净 |

**推荐 A：**

```text
resolve(stock):
  1) board = match boards by id/code → else default
  2) for tag in risk_tags:
        if tag.matching hits stock:
           apply tag.rules onto board   # 同名字段覆盖（如 amplitude）
  3) return board
```

lot / tick 默认跟板块；risk 的 `rules` 里写了才改。

### 「买入规则 / 卖出规则」建议具体成什么

不必再发明含糊的 `buy_rules` 黑盒，拆成引擎能执行的字段：

| 语义 | 字段草稿 | 例子 |
|------|----------|------|
| 买入数量约束 | `min_lot` + `lot_step`（买入必须满足） | 主板买 100 的倍数；科创 ≥200 且可 1 股步进 |
| 卖出数量约束 | `sell_odd_lot_mode`：如 `must_clear_remainder`（不足一手须一次卖完） | A 股零股 |
| 涨跌停能否成交 | 写入 `amplitude`：`allow_enter_at_limit_up` / `allow_exit_at_limit_down`（MP 默认；策略可再覆写） | A 股重要；港美可忽略 |
| 无涨跌停 | `amplitude.ratio: 0`（含 IPO 初期用 risk_tag 覆盖为 0） | 港美；A 新股窗口 |

**和「5. 风险标记」的关系：** ST/*ST 可以是独立标签，命中后 **覆盖** 某条 amplitude（5%），不一定单开「ST 板块」；现有 `default_risk` 就是这思路。

**默认层 + 规则列表（与现 MP 接近）：**

命名：`default` = 未命中时的兜底；`entries` = 科创/创业等**专项板块列表**（勿再叫 `boards.rules`，以免和条目内的执行 `rules[]` 撞名）。

```yaml
boards:
  default:
    description: 默认板块
    rules:                      # 执行约束（统一 rule 格式）
      - type: amplitude
        ratio: 0.10
      - type: lot
        min_lot: 100
        lot_step: 100
  entries:                      # 专项板块（ke_chuang 等），不是又一层「rules」
    - id: ke_chuang_ban
      description: 科创板
      matching:
        match_on: id
        start_with: ["688"]
      rules:
        - type: amplitude
          ratio: 0.20
        - type: lot
          min_lot: 200
          lot_step: 1
    - id: chuang_ye_ban
      description: 创业板
      matching:
        match_on: code
        start_with: ["300"]
      rules:
        - type: amplitude
          ratio: 0.20
```

港美：`entries: []`，`default` 里 amplitude ratio=0、lot 1/1；港股 lot 再走 per-id 数据。

**现有 MP 已有：** amplitude + lot + matching。  
**本轮要补清的：** tick / sell_odd_lot 显式化、港股 per-id lot、涨跌停开关语义；`min_notional` 可选。

---

## 字段级草稿：4. 费用与税费（cost）

原则：**组件列表**，不要写死「只有卖方印花税」。每笔成交按买/卖侧累加命中的组件。

### 单条 `fee_components[]` 字段

| 字段 | 要否 | description（字段本身含义） |
|------|------|------------------------------|
| `key` | 要 | 组件机器名，如 `commission`、`stamp_duty` |
| `description` | **要** | 人读说明：这是什么费/税、向谁收（避免日后只剩 key 忘了） |
| `side` | 要 | 在买/卖/双边哪一侧收取：`buy` / `sell` / `both` |
| `charge` | 要 | 计费大类：`fixed`（按笔定额）或 `dynamic`（按成交条件/比例） |
| `amount` | fixed 时要 | 固定金额（货币同 meta.currency） |
| `rate` | dynamic 时要 | 相对成交额的比例，如 `0.0005` = 万分之五 |
| `min_amount` | dynamic 可选 | 最低收费；有则费用 = max(成交额×rate, min_amount) |
| `round` | 可选 | 取整规则说明或枚举（如港股印花税向上取整到元） |
| `is_tax` | 可选 | 是否算作税（报表分类）；佣金一般为 false |
### 计费只有两大类：`fixed` vs `dynamic`

| 大类 | 含义 | 配置 |
|------|------|------|
| **`fixed`** | 按笔（或按次）收固定金额 | `amount`（如一次 5 元）；与成交额无关 |
| **`dynamic`** | 按条件算，常见是成交额 × 比例 | `rate`；可选 `min_amount`（比例结果与最低额取高，如佣金） |

```yaml
# fixed：一次性 / 按笔定额
- key: some_fixed_fee
  description: 示例固定规费（按笔收取）
  side: both
  charge: fixed
  amount: 5

# dynamic：按成交额比例（可加最低）
- key: stamp_duty
  description: 印花税，仅卖出按成交额比例收取
  side: sell
  charge: dynamic
  rate: 0.0005
  is_tax: true
- key: commission
  description: 券商佣金，买卖双边；有最低额
  side: both
  charge: dynamic
  rate: 0.00025
  min_amount: 5          # 有则 max(额×rate, min)
```

`side`（buy/sell/both）两种都适用。  
每条组件 **必须带 `description`**，只写 key 日后会对不上。  
「按股/按手/开平今不同」等更怪的 dynamic 变体，发现问题再加 `basis` 字段，本轮不展开。

### 三市怎么填（示意）

```yaml
# A 股
costs:
  fee_components:
    - key: commission
      description: 券商佣金
      side: both
      charge: dynamic        # 按成交额比例
      rate: 0.00025
      min_amount: 5         # 有最低时：max(额×rate, min)
    - key: stamp_duty
      description: 印花税（仅卖出）
      side: sell
      charge: dynamic
      rate: 0.0005          # 现行常见 0.05%；历史段可后置
      is_tax: true

# 港股：印花税 side: both, rate: 0.001；另加 trading_fee 等组件
# 美股：可无 stamp_duty；佣金常 0；可选卖出侧 SEC 小费组件
```

**策略 settings 仍可覆盖**某次回测的费率；MP 提供**市场默认**。  
现 `FeeCalculator` 硬编码 A 股默认 → 第 1 层抽到读这组配置。

**本轮不做：** 按历史日期切税率、融资利息、期货开平今——发现问题再补。

---

## 字段级草稿：5. 风险标记

**不要只给一个字符串列表。** 与板块类似：每条 risk tag = **身份 + matching + rules**。

```yaml
risk_tags:
  - id: st
    description: 风险警示股票
    matching:
      match_on: name_prefix
      start_with: ["ST"]
    rules:
      - type: amplitude
        description: ST 幅度 5%
        ratio: 0.05
  - id: star_st
    description: "*ST 等"
    matching:
      match_on: name_prefix
      start_with: ["*ST", "S*ST"]
    rules:
      - type: amplitude
        description: "*ST 幅度 5%"
        ratio: 0.05
  # IPO / 上市初期无涨跌停（科创/创业等前 N 日）— 依赖数据时段
  - id: ipo_no_limit
    description: 上市初期无涨跌停窗口
    matching:
      match_on: data_period
      data_key: stock.ipo_no_limit_periods
    rules:
      - type: amplitude
        description: 窗口内关闭涨跌停
        ratio: 0
  # 停牌 / 个股暂停
  - id: trading_halt
    description: 停牌或暂停交易日
    matching:
      match_on: data_period
      data_key: stock.halt_periods
    rules:
      - type: tradable
        allow_enter: false
        allow_exit: false
```

**优先级提醒：** 同一标的若同时命中多个 tag，后扫覆盖先扫（实现时固定顺序；ST 与 IPO 窗口不应长期重叠）。`ipo_no_limit` 用 `ratio: 0` 盖掉板块 20%。

### 单条结构

| 字段 | 要否 | description |
|------|------|-------------|
| `id`（或 `name`） | 要 | 标签主键，如 `st`、`trading_halt` |
| `description` | 要 | 人读说明 |
| `matching` | 要 | 如何命中：`match_on` + 条件（名称前缀、数据时段、id/code 等） |
| `rules` | 要 | 命中后生效的统一 Rule 列表；ST 常用 `amplitude`，halt 常用 `tradable` |

### 与第 3 类板块的关系

```text
1) 按 id/code 命中板块 → lot、默认 amplitude…
2) 再扫 risk_tags[]：matching 命中则 rules 覆盖同 type（ST 幅度覆盖创业板 20%→5%）
```

A 股常用 `st` / `star_st`；美股可用 `trading_halt`（依赖 halt 数据，无数据则空列表）。  
**全市场熔断**（指数跌幅触发暂停）不塞进个股 risk_tags；日线可简化为数据/日历标记，盘中完整模型属引擎后置。  
可选 profile 级 `auto_inject`：是否自动加载 matching 所需数据；**禁止**引擎写死「有股票K就注入 ST」。

---

## 横切设计：统一 Rule + 标的级 Map

### 1) Rule 通用格式（boards / risk_tags 共用）

凡「命中后改执行约束」的地方，都用同一套 `rules[]`，不要板块一套、ST 一套字段名。

**Matching / description 放哪：**

| | matching | description |
|--|----------|-------------|
| **板块 / risk_tag 条目** | **要**（命中整桶） | **要** |
| **单条 rule** | **不要**（避免每条重复 matching） | 建议有，不强制 |

```yaml
# 单条 rule：用 type 区分；无 matching；description 建议有
- type: amplitude
  description: 默认涨跌停 ±10%；贴板开平门闸
  ratio: 0.10                 # 0 = 关闭涨跌停（港美 / IPO 窗口）
  price_round_decimals: 2     # 可选；涨跌停价取整
  allow_enter_at_limit_up: false    # 涨停是否允许买入（A 股常用 false）
  allow_exit_at_limit_down: false   # 跌停是否允许卖出（A 股常用 false）

- type: lot
  description: 主板整手 100
  min_lot: 100
  lot_step: 100

- type: tick
  description: 固定最小变动 或 价位表（二选一）
  size: 0.01                  # 与 table_id 互斥：有 size 则固定 tick
  # table_id: hk_spread       # 港/澳：指向价位表（MP 或 pack 注册的表 id）

- type: sell_odd_lot
  description: ...
  mode: must_clear_remainder

- type: min_notional
  description: ...
  amount: 500

- type: tradable
  description: 停牌日不可开平
  allow_enter: false
  allow_exit: false
```

| `type: amplitude` 字段 | 说明 |
|------------------------|------|
| `ratio` | 相对前收幅度；`0` = 无涨跌停 |
| `price_round_decimals` | 可选，涨跌停价小数位 |
| `allow_enter_at_limit_up` | 贴涨停是否允许开多/买入；默认策略可覆写 |
| `allow_exit_at_limit_down` | 贴跌停是否允许平多/卖出 |

| `type: tick` 字段 | 说明 |
|-------------------|------|
| `size` | 固定 tick；与 `table_id` **二选一** |
| `table_id` | 价位表 id（按价格带查 tick）；港股主路径 |

| 约定 | 说明 |
|------|------|
| 共用处 | `boards.default.rules`、`boards.entries[].rules`、`risk_tags[].rules` |
| 合并 | 后层覆盖同 `type`（risk 盖 board） |
| 不塞进这套 | **cost** 仍用 `fee_components` |
| 扩展 | 新约束 = 新 `type` + 字段 |
| 熔断 vs 涨跌停 | 涨跌停 = `amplitude`；个股 halt = `tradable` + `data_period`；**全市场熔断**不进个股 Rule（日线用数据/日历标记；盘中属第 3 层） |

`trading`（T+、做空）仍是整市场标量，不必改成 rules 列表。

### 2) 标的级 Map（如每只港股不同 lot）

板块 matching **盖不住**「每票一个 board lot」时，需要 **map / 数据源**，不要把几千行写进 profile。

**推荐解析顺序：**

```text
1) instrument_maps 或数据字段（最具体）
2) boards / risk_tags 命中的 rules
3) boards.default
```

**配置形态（profile 只声明「怎么取」，不内嵌全表）：**

```yaml
instrument_maps:
  lot:
    description: 每股整手；港股以数据为准
    # 主路径：从数据读
    source: data              # data | inline | rules_only
    data_key: stock.list      # 或独立 map 表契约
    field: board_lot          # 列名；也可 { min_lot, lot_step }
    # 稀疏覆盖（例外几只才写进 profile）
    overrides:
      "0700.HK":
        min_lot: 100
        lot_step: 100
```

| `source` | 含义 |
|----------|------|
| `data` | 从 list/旁表读该标的 lot（**港股主路径**；见 [examples/hong_kong.md](examples/hong_kong.md)） |
| `inline` | 仅用 `overrides` 小 map（标的少时；美股示意见 [examples/us_stock.md](examples/us_stock.md)） |
| `rules_only` | 不用 map，只靠板块 rules（**A 股主路径**；美股也可） |

同理可加 `instrument_maps.tick` 等，结构相同。  
**数据表：** list 加列或 `cust_*` map 表；属 userspace pack，MP 只挂 `data_key`/`field`。

---

## 覆盖性 review（相对 A/港/美调研「必须 / 后置」）

**结论（日线股票回测）：骨架能 cover 三市「必须进规则」主轴；不能自称 cover 调研里所有 event。**  
缺的分三类：**应补进 schema 的缺口**、**示例未写齐**、**有意后置**。

### Rule `type` 一览（当前）

| type | 用途 | 三市 |
|------|------|------|
| `amplitude` | 涨跌停；0=关 | A 必须；港美关 |
| `lot` | min/step | 三市；港靠 map |
| `tick` | 固定 size 或价位表 | 三市；港表后置可简化 |
| `sell_odd_lot` | 零股一次清 | A |
| `min_notional` | 最低名义 | 澳校验；A/港/美可空 |
| `tradable` | 开平门闸 | 停牌/halt |

横切：`instrument_maps`、`fee_components`、`trading.*`、`meta.*`、`risk_tags`。

### 对照调研：已 cover

| 调研项 | 挂法 |
|--------|------|
| 日历 / 货币 / 时区 / UI 色 / 年化 / RF | `meta` |
| 当日可否卖 vs 交收 | `sell_restriction_t_plus` + 可选 `settlement_t_plus` |
| 做空开关 | `allow_short`（借券模型后置） |
| A 板块涨跌幅 + 手数 + 零股 + tick | `boards` + rules |
| ST→5% | `risk_tags` + `amplitude` |
| 港每股 lot / 美特例 | `instrument_maps` |
| 印花税买卖侧 / 佣金 / 英买方税形态 | `fee_components.side` |
| 个股停牌 / halt | `risk_tags` + `tradable` |
| 欧/澳轴校验（买方税、tick 表、`min_notional`） | 字段已留 |

### Schema 缺口（已补）

| 缺口 | 落点 |
|------|------|
| IPO / 上市初期无涨跌停 | `risk_tags.ipo_no_limit` + `match_on: data_period` + `amplitude.ratio: 0` |
| 涨跌停触及开平门闸 | `amplitude.allow_enter_at_limit_up` / `allow_exit_at_limit_down` |
| `tick` 价位表 | `size` **或** `table_id` 二选一 |
| `match_on: data_period` | matching 正文已定；halt / IPO 共用 |
| 全市场熔断 | 不进个股 Rule；日线数据/日历；盘中第 3 层 |

### 示例

| 项 | 状态 |
|----|------|
| `examples/hong_kong.md` | 见同目录（双边印花税 + lot `data` + tick `table_id`） |
| A 股停牌 / IPO 窗口 | `examples/china_a_stock.md` 已含 |
| 过户费 / SEC fee | 可当 `fee_components` 行；示例可省略 |

### 有意不 cover（保持后置）

集合竞价与盘中申报带、单笔上限、融资融券/保证金/PDT、借券、碎股独立盘精细价、盘前盘后、交收资金占用细节、公司行为（分红拆股属数据层）、ETF 专属费率、人民币柜台等。

### Event 种类怎么理解

本骨架 cover 的是 **交易约束 event/状态**（板块规则、ST、停牌、halt、费用侧），不是行情/公司行为事件总线。  
「种类」= 市场大类 equity 下的 **市场 profile + boards + risk_tags**，不是另开期货/期权种类。

---

## Todo（Phase B / C）

- [x] 定五大类与字段草稿  
- [x] 统一 Rule 格式 + instrument_maps（标的级 lot 等）  
- [x] 覆盖性 review（上节）  
- [x] 补 schema 缺口：IPO 无幅度、amplitude 门闸字段、tick `table_id`、`data_period` matching  
- [x] 补 `examples/hong_kong.md`（+ A 停牌 / IPO 条）  
- [x] Phase C `MP_DESIGN.md`（对照现有 MP：抽/扩 + settings 总结构）  
- [x] 回头更新上级 [TODO.md](../TODO.md) 第 1/2 层清单（与 MP_DESIGN 同步）

