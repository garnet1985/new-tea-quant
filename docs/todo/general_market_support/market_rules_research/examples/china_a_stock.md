# 示例配置：中国 A 股（`china_a_stock`）

> 新规则骨架示意，非现网可加载文件。数值对照现 `settings.py` + 规则调研。

```yaml
meta:
  id: china_a_stock
  name: 中国A股
  description: 沪深京 A 股现货；涨跌停与整手按板块/ST 区分
  location: CN
  currency: CNY
  calendar: SSE
  timezone: Asia/Shanghai
  pnl_color_rule: red_up
  trading_days_per_year: 242
  risk_free_key: macro.shibor

trading:
  sell_restriction_t_plus: 1
  allow_short: false

boards:
  default:
    description: 主板等默认（未命中专项规则时）
    rules:
      - type: amplitude
        description: 默认涨跌停 ±10%；贴板默认不可买涨停/卖跌停
        ratio: 0.10
        price_round_decimals: 2
        allow_enter_at_limit_up: false
        allow_exit_at_limit_down: false
      - type: lot
        description: 买入 100 股整数倍
        min_lot: 100
        lot_step: 100
      - type: sell_odd_lot
        description: 不足一手须一次性卖出
        mode: must_clear_remainder
      - type: tick
        description: 最小变动价位 0.01 元
        size: 0.01
  entries:
    - id: ke_chuang_ban
      description: 科创板
      matching:
        match_on: id
        start_with: ["688"]
      rules:
        - type: amplitude
          description: 科创板涨跌停 ±20%（IPO 窗口由 risk_tags 关停）
          ratio: 0.20
          allow_enter_at_limit_up: false
          allow_exit_at_limit_down: false
        - type: lot
          description: 不少于 200 股，可 1 股递增
          min_lot: 200
          lot_step: 1
    - id: chuang_ye_ban
      description: 创业板
      matching:
        match_on: id
        start_with: ["300"]
      rules:
        - type: amplitude
          description: 创业板涨跌停 ±20%
          ratio: 0.20
          allow_enter_at_limit_up: false
          allow_exit_at_limit_down: false
    - id: bei_jiao_suo
      description: 北交所
      matching:
        match_on: id
        start_with: ["43", "83", "87", "88", "92"]
      rules:
        - type: amplitude
          description: 北交所涨跌停 ±30%
          ratio: 0.30
          allow_enter_at_limit_up: false
          allow_exit_at_limit_down: false
        - type: lot
          description: 100 起、1 股步进（示意）
          min_lot: 100
          lot_step: 1

instrument_maps:
  lot:
    description: A 股以板块 rules 为主
    source: rules_only

costs:
  fee_components:
    - key: commission
      description: 券商佣金，买卖双边；比例+最低额
      side: both
      charge: dynamic
      rate: 0.00025
      min_amount: 5
      is_tax: false
    - key: stamp_duty
      description: 印花税，仅卖出；现行常见成交额 0.05%
      side: sell
      charge: dynamic
      rate: 0.0005
      is_tax: true

# 先板块，再 risk_tags 覆盖同 type
risk_tags:
  - id: st
    description: 风险警示股票
    matching:
      match_on: name_prefix
      start_with: ["ST"]
    rules:
      - type: amplitude
        description: ST 涨跌停 ±5%（覆盖板块幅度）
        ratio: 0.05
        allow_enter_at_limit_up: false
        allow_exit_at_limit_down: false
  - id: star_st
    description: "*ST 等严重警示"
    matching:
      match_on: name_prefix
      start_with: ["*ST", "S*ST"]
    rules:
      - type: amplitude
        description: "*ST 涨跌停 ±5%"
        ratio: 0.05
        allow_enter_at_limit_up: false
        allow_exit_at_limit_down: false
  - id: ipo_no_limit
    description: 上市初期无涨跌停（科创/创业等前 N 日）
    matching:
      match_on: data_period
      data_key: stock.ipo_no_limit_periods
    rules:
      - type: amplitude
        description: 窗口内关闭涨跌停
        ratio: 0
  - id: trading_halt
    description: 停牌日不可交易
    matching:
      match_on: data_period
      data_key: stock.halt_periods
    rules:
      - type: tradable
        description: 停牌不可开平
        allow_enter: false
        allow_exit: false
```
