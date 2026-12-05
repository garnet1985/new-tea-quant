"""市场交易规则（``modules.market_rules``）。

公开门面::

    from core.modules.market_rules import MarketRules

    MarketRules.mount("china_a_stock")
    rules = MarketRules.current()

类型::

    from core.modules.market_rules.contracts import MarketRuleset, LotSizeResolved
"""

from core.modules.market_rules.market_rules import MarketRules

__all__ = ["MarketRules"]
