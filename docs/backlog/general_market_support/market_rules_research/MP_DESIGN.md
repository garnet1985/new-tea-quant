# Phase C — 股票 Market Profile 设计草图

> 前置：[COMMON_RULES.md](./COMMON_RULES.md) · 示例：[examples/](./examples/)  
> **本文只定接口与 settings 形状；不落地代码。**  
> 范围：股票 equity（A / 港 / 美）；期货/期权另轨。

## 目标

1. **第 1 层（抽取）：** strategy/BE 里已有的市场硬编码 → 一律走 MP API；A 股日线零回归。  
2. **第 2 层（扩展）：** 新能力表达港/美可信日线（lot map、fee 组件、tick 表、tradable、做空开关等）。  
3. Settings 形状对齐 [COMMON_RULES](./COMMON_RULES.md) 五大类；实现可渐进迁移，**禁止**长期兼容垫片。

## 现有 MP（对照）

| 现状 | 位置 | 问题 |
|------|------|------|
| `meta.name/description` | settings | 缺 calendar / currency / 年化 / RF |
| `ui.pnl_polarity` = `cn`/`intl` | settings + `pnl_polarity()` | 改为 `meta.pnl_color_rule` = `red_up`/`green_up` |
| `settlement.t_plus` + `is_allowed_to_sell` | 语义混「交收」与「卖出限制」 | 拆成 `trading.sell_restriction_t_plus`；可选 `settlement_t_plus` |
| `amplitude_limit` + `lot_size` 两套 parallel rules | A 配置完整；港美 stub | 合并为 `boards` + 统一 `rules[]` |
| `default_risk` ST 比例 | 嵌在 amplitude | 升为 `risk_tags[]`（matching + rules） |
| 无 fee / calendar / tick / tradable / short | — | 第 1～2 层补 |

公开门面：新模块 `modules.market_rules` 的 `MarketRules`（`mount` / `current`）+ `contracts`；**不再扩展** `market_id`。

---

## 目标 settings 总结构

与示例 YAML 一致（机器可读 SSOT 草稿）：

```text
meta:          # 1
trading:       # 2
boards:        # 3  default + entries[]
instrument_maps:
costs:         # 4  fee_components[]
risk_tags:     # 5
```

完整样例见：

- [examples/china_a_stock.md](./examples/china_a_stock.md)  
- [examples/hong_kong.md](./examples/hong_kong.md)  
- [examples/us_stock.md](./examples/us_stock.md)

**解析优先级（执行约束）：**

```text
1) instrument_maps（lot/tick 等标的级）
2) risk_tags 命中 rules（后扫覆盖）
3) boards.entries 命中 rules
4) boards.default
```

Matching：`id` | `code` | `name_prefix` | `data_period`（见 COMMON_RULES）。

---

## 第 1 层：抽取（行为对齐 A 股现状）

从调用方硬编码抽到 MP；**A 股数值/行为不变**。

| 能力 | 建议 API（名可微调） | 配置来源 | 调用方现状 |
|------|----------------------|----------|------------|
| 开市日表键 | `calendar_market_id()` → `meta.calendar` | meta | 写死 SSE |
| 费用默认 | `fee_components()` / `fee_defaults()` | costs | FeeCalculator A 默认 |
| 无风险利率键 | `risk_free_key()` | meta | 写死 SHIBOR |
| 年化交易日 | `trading_days_per_year()` | meta | 写死 252 |
| 已知风险标签 | `known_risk_tags()` | risk_tags[].id | ST whitelist 写死 |
| 卖出限制 | `is_allowed_to_sell(days_held)` | `trading.sell_restriction_t_plus` | 已有；改读新字段 |
| 涨跌幅 / 手数 / 零股 | 现有方法保留 | boards + risk_tags | 已有；settings 形状迁移 |
| UI 涨跌色 | `pnl_color_rule()` | meta | 现 `pnl_polarity` |

**第 1 层不做：** 港股 lot 数据驱动、tick 价位表、halt 门闸、做空全模型——可先 stub/默认，API 壳可预留。

**迁移注意：**

- `settlement.t_plus` → `trading.sell_restriction_t_plus`（A=1，港美=0）；勿把美交收 T+1 写进卖出门闸。  
- `pnl_polarity` cn/intl → `pnl_color_rule` red_up/green_up；改完删除旧名（0.x 无兼容别名）。  
- amplitude/lot 两套 `rules` → 合并进 `boards`；ST 从 `default_risk` → `risk_tags`。

---

## 第 2 层：扩展（港/美日线可信）

| 能力 | 建议 API | 配置 | 优先级 |
|------|----------|------|--------|
| 货币 | `currency()` | meta | 高 |
| 做空开关 | `allow_short()` | trading | 高 |
| 每股 lot | `resolve_lot_size` 读 map | instrument_maps.lot | 港必须 |
| tick | `tick_size(price)` | tick size 或 table_id | 港限价/取整 |
| 贴板开平默认 | `allow_enter_at_limit_up` 等 | amplitude 字段 | A 已有策略开关 → 升 MP |
| 可交易性 | `is_tradable(id, date)` | risk_tags + tradable | 停牌/halt |
| IPO 无幅度 | 经 risk resolve | ipo_no_limit + data_period | A |
| 交收说明 | 可选 getter | settlement_t_plus | 低（不驱动卖出） |
| min_notional | 可选 | rule type | 澳/后置 |

杠杆 / 保证金 / PDT / 借券：**候选**，不进本轮第 2 层必做。

---

## 统一 Rule → 服务层映射

| Rule `type` | 现有服务 / 方法 | 改动 |
|-------------|-----------------|------|
| `amplitude` | AmplitudeLimitService | 加门闸字段；ratio=0；risk_tags 覆盖 |
| `lot` | LotSizeService | + instrument_maps |
| `tick` | 无 | 新 TickService（size 或 table） |
| `sell_odd_lot` | 卖出校验已有 | 显式读 rule |
| `min_notional` | 无 | 可选校验 |
| `tradable` | 无 | 新门闸；依赖 data_period |

Fee 不进 Rule：`FeeCalculator` 读 `costs.fee_components`（side / fixed|dynamic）。

---

## 与四层改造的关系

```mermaid
flowchart TD
  subgraph research [Rules research done]
    A[Phase A market docs]
    B[COMMON_RULES + examples]
    C[MP_DESIGN this doc]
  end
  subgraph impl [Implementation later]
    L1[Layer1 extract to MP]
    L2[Layer2 expand APIs]
    L3[Layer3 intraday engine]
    L4[Layer4 UI]
  end
  A --> B --> C
  C --> L1 --> L2
  L2 --> L3
  L2 --> L4
```

- 第 3 层：session、全市场熔断盘中态、可覆写撮合——**不**塞进本 settings 主结构。  
- 数据 pack：list / halt / IPO 窗口表在 userspace；MP 只挂 `data_key`。

---

## 实现顺序建议（代码阶段）

1. 扩 `meta` + `trading` 字段与 getters；改名卖出限制 / pnl_color_rule；调用方去硬编码（第 1 层）。  
2. 费用组件进 MP；FeeCalculator 改读 profile。  
3. settings 迁到 `boards` + `risk_tags`；A 零回归。  
4. `instrument_maps` + 港 lot；`tick` table；`tradable` / IPO 窗口（第 2 层）。  
5. 再动第 3/4 层。

**分支约定：** 每模块 `module_info.version` 本分支最多 bump 一次。

---

## 明确不做

- 股票 MP 内预埋期货乘数/盯市/到期。  
- 为旧 settings 键长期留 proxy/别名。  
- 引擎写死「有股票 K 就注入 ST」。  
- 公司行为（分红拆股）进 MP（属数据层）。
