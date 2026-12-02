# Market Rules 快速开始

**模块：** `modules.market_rules` · **版本：** `0.1.0`

**最低支持核心版本：** `>=0.5.0`

```python
from core.modules.market_rules import MarketRules

MarketRules.mount("china_a_stock")
rules = MarketRules.current()

assert not rules.is_allowed_to_sell(0)
assert rules.is_allowed_to_sell(1)
assert rules.get_limit_ratio_for_stock("688001.SH") == 0.2
assert rules.calendar_market_id() == "SSE"
```

Userspace 覆盖：在 `userspace/system/config/markets/china_a_stock.json` 写部分字段即可与 core 合并。

列出：`python cli.py ls market_rules`
