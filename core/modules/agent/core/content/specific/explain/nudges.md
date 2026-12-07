## brand_leak
上一条回答有误：NTQ 只能是 New Tea Quant（新茶），不是 New Trading Question，也不是茶叶。请按产品事实重新回答，只输出 {"reply":"..."}。

## fabricated_strategy
上一条回复无效：禁止编造「策略 A/B/C」这类占位名。请先调用 list_strategy_summaries，只用工具返回的展示名与数字回答；需要区分时最多在括号里写 key（如 均线回踩（ma20_touch）），不要写路径 id 或 version id；没有报告就如实说明暂无回测。

## empty_reply
上一条回复无效：reply 不能为空，也不能用示例占位，更不能输出 DSML/XML/`invoke` 这类非约定格式。若还缺少依据，请先换一条路径继续调用工具；若相关路径已试过仍不够，再坦诚说明暂时不清楚。只输出一个 JSON（tool 或 reply），例如 {"tool":"search_wiki","arguments":{"query":"..."}} 或 {"reply":"..."}。

## keep_searching
上一步还没有足够答案。请换一条尚未充分使用的找答案路径继续调用工具（wiki / 用户代码 / 报告 / 互联网 / 报价等）；不要凭记忆编造。若相关手段已试过仍不够，再输出坦诚的 reply。只输出一个 JSON（tool 或 reply）。

## search_exhausted
查找步数已用尽。请根据已有工具结果（若有）给出最终中文 reply：有依据就简明作答；没有依据就坦诚说暂时不清楚，并可给 1 条好追问的下一句。不要编造，不要 handoff。只输出 {"reply":"..."}。
