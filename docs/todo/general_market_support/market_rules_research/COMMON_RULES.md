# 股票共性规则配置（Phase B）

> **范围：仅股票（A / 港 / 美；欧/澳作轴校验）。**  
> 期货/期权等不进本表。  
> 前置：[china_a_stock.md](./china_a_stock.md) · [hong_kong.md](./hong_kong.md) · [us_stock.md](./us_stock.md)

## 配置大类（已对齐）

原先「元数据里塞基本交易规则」易混；现拆开：

| 大类 | 管什么 | 典型配置项（语义草稿） |
|------|--------|------------------------|
| **1. 元数据** | 市场身份、日历、报表/UI 上下文 | `id`/`name`/`description`/`location`/`currency`/`calendar`/`timezone`；`pnl_polarity`（UI 红绿）；`trading_days_per_year`（年化）；`risk_free_key`（无风险利率数据键） |
| **2. 基本交易规则** | 整市场一层的交易约定 | `sell_restriction_t_plus`（**交易限制**，非交收）、`allow_short`；可选交收说明（不驱动卖出门闸） |
| **3. 品种 / 板块限制** | 按票或按板块变化的执行边界 | `amplitude`、`lot`、`tick`、可选 `min_notional` |
| **4. 费用与税费** | 税 + 佣金 + 征费 | `fee_components[]` |
| **5. 风险标记** | 异常/警示状态 | `known_risk_tags`；与幅度联动（如 ST→5%） |

**不放进本表：** FillMatcher / 亚日 session、杠杆全模型、数据 pack。

**切法要点：** 1 = 描述与计量上下文；2 = 整市场交易门闸；3 = 按标的匹配；4 = 成本；5 = 状态词表。

---

## 大类对照：A / 港 / 美

### 1. 元数据

| 项 | A | 港 | 美 |
|----|---|----|----|
| currency | CNY | HKD | USD |
| calendar | SSE（实践） | HKEX | NYSE 等 |
| pnl_polarity（UI 红绿） | cn | intl | intl |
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
| 1 元数据 | `pnl_polarity`、meta 名 | `calendar_market_id`、currency、年化/RF | — |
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
| `pnl_polarity` | **要** | UI 涨跌/盈亏颜色习惯：`cn`=红涨绿跌（红赚绿亏），`intl`=绿涨红跌 |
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
  pnl_polarity: cn             # UI：cn 红涨绿跌 / intl 绿涨红跌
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

### Matching：`id` vs `code`

| 模式 | 匹配字段 | 用途 |
|------|----------|------|
| **id matching** | 完整标的 id（如 `688001.SH`） | 带交易所后缀的宇宙；前缀/列表/正则都可 |
| **code matching** | 本地代码 / 裸代码（如 `688001`） | 不关心后缀、或 list 上另有 `code` 列时 |

配置里显式写 `match_on: id | code`，避免引擎猜。风险标签命中是第三条路径：`match_on: risk_tag`（或 `status_tags`），用于 ST 等。

```yaml
matching:
  match_on: id          # 或 code / risk_tag
  start_with: ["688"]   # 示例：id/code 前缀
# 或
matching:
  match_on: risk_tag
  tags: ["st", "star_st"]
```

### 风险标记放哪？

**放在第 5 类「风险标记」，不要塞进第 2 类「基本交易规则」。**

| | |
|--|--|
| **第 2 类 basic trading** | 整市场门闸：T+卖出限制、是否允许做空——和「这只票是不是 ST」无关 |
| **第 5 类 risk tags** | 本市场**有哪些**异常词表（`known_risk_tags`），以及标签从哪来（数据/名称解析） |
| **和第 3 类的挂钩** | 见下「优先级」：ST 等应 **override 板块涨跌幅** |

### 优先级：ST 等 vs 板块规则

**要有优先级。** 例：创业板/科创板默认 ±20%，但该票若带 `st`/`star_st`，实际涨跌停应为 **±5%**，不能仍用 20%。

建议约定（二选一，Phase C 定一种）：

| 方案 | 做法 | 说明 |
|------|------|------|
| **A. 分层 overlay（推荐，贴近现网）** | 先按 id/code 命中板块 rule → 再查风险标签 overlay（`risk_overlays` / 现有 `default_risk`）**强制覆盖 amplitude** | 标签层永远高于板块层；实现简单、语义清楚 |
| **B. 统一 rules 列表 + priority** | 所有 rule（含 `match_on: risk_tag`）带 `priority`；分数高者胜，或「先匹配风险再匹配板块」 | 更灵活，但要规定并列与继承 lot 时 amplitude 谁说了算 |

**推荐 A：**

```text
resolve(stock):
  1) board_rule = match id/code rules → else default   # 得 lot、默认 amplitude…
  2) if stock has risk_tag in risk_overlays:
        board_rule.amplitude = overlay.amplitude       # ST 覆盖涨跌幅
  3) return board_rule
```

lot / tick 通常仍跟板块；**只覆盖涨跌幅**（除非某 overlay 显式改 lot）。  
第 5 类提供词表；第 3 类提供 `risk_overlays`（或 rules 里的 tag 条 + 明确高于 id 匹配）。

### 「买入规则 / 卖出规则」建议具体成什么

不必再发明含糊的 `buy_rules` 黑盒，拆成引擎能执行的字段：

| 语义 | 字段草稿 | 例子 |
|------|----------|------|
| 买入数量约束 | `min_lot` + `lot_step`（买入必须满足） | 主板买 100 的倍数；科创 ≥200 且可 1 股步进 |
| 卖出数量约束 | `sell_odd_lot_mode`：如 `must_clear_remainder`（不足一手须一次卖完） | A 股零股 |
| 涨跌停能否成交 | 可放策略开关；MP 可给默认 `allow_enter_at_limit_up` / `allow_exit_at_limit_down` | A 股重要；港美可忽略 |
| 无涨跌停 | `amplitude.ratio: 0` 或 `enabled: false` | 港美 |

**和「5. 风险标记」的关系：** ST/*ST 可以是独立标签，命中后 **覆盖** 某条 amplitude（5%），不一定单开「ST 板块」；现有 `default_risk` 就是这思路。

**默认层 + 规则列表（与现 MP 接近）：**

```yaml
boards:  # 或 instrument_rules
  default:
    amplitude:
      ratio: 0.10              # 默认涨跌停；港美写 0 表示关闭
      # enabled: true
    lot:
      min_lot: 100
      lot_step: 100
    sell_odd_lot_mode: must_clear_remainder
    tick: 0.01
    # min_notional: null
  rules:
    - key: ke_chuang_ban
      description: 科创板
      matching:
        match_on: id          # 或 code
        start_with: ["688"]
      amplitude:
        ratio: 0.20
      lot:
        min_lot: 200
        lot_step: 1
    - key: chuang_ye_ban
      description: 创业板
      matching:
        match_on: code
        start_with: ["300"]
      amplitude:
        ratio: 0.20
      # lot 继承 default
    - key: st_limit
      description: ST 涨跌幅覆盖
      matching:
        match_on: risk_tag
        tags: ["st", "star_st"]
      amplitude:
        ratio: 0.05
```

港美：`rules: []`，`default.amplitude.ratio: 0`，`default.lot.min_lot/step: 1`；港股 lot 再走 per-id 数据。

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

## Todo（Phase B）

- [x] 定五大类  
- [x] 元数据 / 基本交易规则 / 品种·板块字段草稿（板块先用这些，缺了再补）  
- [ ] 确认 cost 字段（当前）  
- [ ] 风险标记  
- [ ] 汇总进 Phase C `MP_DESIGN.md`  
