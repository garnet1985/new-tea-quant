# 未完成与止损止盈

**状态：** 两组都已接上（2026-12-15）。  
**模块：** `core/modules/strategy`。报告展示在 FED，只按契约画。  
**约定：** 先做第 1 组，再做第 2 组。做完勾掉。口径补 strategy `docs/DECISIONS.md`。本分支 strategy 已是 0.6.2，只加 changelog，不再升号。

---

## 1. 未完成交易

未完成不进总成绩。它回答的是「拿到回测结束那天，账上还剩什么」，不是「这些交易赢了还是输了」。

### 已拍板

1. **已平仓：** 有退出日，且退出原因不是样本边界（`simulate_end`、`enumeration_end`、`backtest_end`）。`max_holding` 算已平仓。胜率和收益率分布用同一批。
2. **期末未平仓：** 已经进场，到样本最后一天还没有这笔退出。样本结束时写盯市快照，不写成卖出。
3. **快照不进** 胜率、平均收益率、持有天数、盈亏结构、年化、换手。
4. **投资模拟的总资产、总收益率、夏普继续含这笔盯市**（那是账户）。总收益率旁写明含未实现。
5. **三份报告在总成绩下面各加一块「期末未平仓」。** 总成绩里不再放「未完成持仓数」和「机会完整度」。

### 1.1 一条分界，一张盯市快照

`RoiDistribution.counts_as_closed_trade` 已把样本边界排除在胜率外。收益率分布仍把 `max_holding` 和样本边界一起算成截断丢掉。机会盘点用 `lifecycle == complete` 算完成，平均持续天数只要有 `holding_days` 就计入。价格回测把同一个未平仓数存成 `total_open_investments` 和 `total_unfinished_investments`。

样本结束时给未平仓写快照，字段进报告行，不写 `exit_date` / `exit_reason`：

- 盯市日、盯市价、剩余股数、盯市盈亏、已持有天数
- 价格回测按信号层一股口径估
- 投资模拟用账户剩余股数和最后收盘价，与净值曲线同一笔数

- [x] 已平仓 / 期末未平仓只留这一条分界；`max_holding` 留在已平仓
- [x] 未平仓行带盯市快照，不写成卖出
- [x] 去掉重复的未平仓计数字段，只留一个

位置：`price_metrics.py` `counts_as_closed_trade` / `RoiDistribution.compute`；`investment.py` 样本结束；价格与机会盘点的结果行；`portfolio` `daily_mtm.py`。

### 1.2 成绩里漏进来的分母

价格回测「每笔平均盈利」用已平仓利润，除以含未平仓的总笔数。机会盘点平均持续天数会把没有退出日的行算进去。

- [x] 「每笔平均盈利」只除已平仓笔数
- [x] 机会盘点平均持续天数只统计有退出日的机会
- [x] 胜率、平均收益率、收益率分布、年化的分母都是已平仓

位置：`price_factor/report_manager/overall_report.py` `build_from_scan`；`enumerator/.../opportunity_metrics.py` `TimingDispersion.compute`。

### 1.3 报告上的「期末未平仓」

三份报告同一块，放在总成绩下面。总成绩里拿掉「未完成持仓数」和「机会完整度」。

| 行 | 机会盘点 | 价格回测 | 投资模拟 |
| --- | --- | --- | --- |
| 笔数 | 未平仓 / 全部入场，和占比 | 同左 | 同左 |
| 拿了多久 | 仍持有天数的中位数、最长 | 同左 | 同左 |
| 盯市结果 | 不报钱 | 盯市涨的几笔、跌的几笔、中位盯市收益率。标明未成交 | 未实现盈亏金额，以及它占最终总资产的比例 |

短表按盯市盈亏排序。点股票沿用现有 K 线；K 线上只有买入，没有假卖出。投资模拟逐笔表已把未平仓标成「未平仓」，保留，并加上「只看未平仓」。

不给未平仓做年化，不放进赢亏次数。

- [x] 三份 `overall_report` 增加这块的字段
- [x] 机会盘点、价格回测、投资模拟的总成绩不再展示完成度 / 未平仓笔数
- [x] FED 三份报告各加「期末未平仓」
- [x] 投资模拟总收益率注明含未实现；逐笔表可只看未平仓

位置：三份 `overall_report.py`；`core/ui/fed/src/containers/strategyReport/` 下 `opportunityEnumerateReport.js`、`priceFactorReport.js`、`capitalAllocationReport.js`、`portfolioTradeLifecycleTable.js`。

### 1.4 命令行和助手

成绩后面加一行，例如：期末未平仓 12 笔，盯市 −1.2%，未计入胜率。助手读报告时用同一句，不要把未平仓算进胜率。

- [x] CMD `present` 在成绩后加这一行
- [x] 助手摘要与成绩分句，不把未平仓写进胜率

位置：三份 `overall_report.py` 的 `present`；`core/modules/agent/core/infra/present/`。

---

## 2. 止损止盈怎么成交

固定比例的止损、止盈现在用当天最低 / 最高判断触发，成交价却是 `exit_price`，默认当天收盘。最低打到止损、收盘又拉回去时，原因是止损，账上按收盘，亏损被记轻。日线已有开、高、低、收（后复权同形），按档位成交不用新数据。分钟线 `stock.kline.1h` 是空演示表，不依赖它。

### 已拍板

1. **穿过档位、当天能卖：** 开盘还在档位内侧，最低或最高穿过档位 → 按档位价成交。止损看最低，止盈看最高，基准是入场后复权价。
2. **开盘已经跳过档位：** 按开盘价成交。当天没有在档位上成交过。
3. **跌停卖不出、进场当天 T+1 不能卖：** 沿用现有规则。下一天开盘已经穿过，同样按开盘价。
4. **同一根 K 线又打止损又打止盈，开盘在两者中间：** 日线看不出谁先发生。保持 `target_check_order`，默认先止损。不加「日内路径」开关。
5. **滑点保持默认 0。** 成交价定下来之后，仍走现有 `exit_bps`（出场下浮）。不把编出来的基点写进 standard / strict / ideal / extreme。
6. **这条只覆盖有档位价的目标：** 比例止损、比例止盈、保护性止损、动态止损。保护性和动态止损的触发也改看当天极值（止损看最低，止盈看最高），成交同样是档位或跳空开盘。`custom` 阶段没有档位价，到期、强平、退市仍用 `exit_price`。
7. **收益率仍是后复权成交价对后复权入场价。** 资金仍是买入股数 × 买入未复权价 × 这个收益率。K 线标注用同一笔的前复权对应价，不再标收盘。

### 2.1 触发日的成交价

`_check_stop_loss` / `_check_take_profit` 已用最低 / 最高判断。`_resolve_exit_price` 再按 `exit_price`（默认 `close`）报价。`GoalSettings.exit_price` 能算出档位价，成交没走它。

- [x] 比例止损、止盈、保护性止损、动态止损：开盘在内侧且极值穿过 → 后复权成交价 = 档位价
- [x] 开盘已在档位外侧或贴住档位 → 后复权成交价 = 开盘价
- [x] 然后才套 `exit_bps`；模板里的滑点仍为 0
- [x] 跌停、T+1 门禁不动
- [x] 到期、强平、退市、`custom` 阶段仍用 `exit_price`
- [x] 测试：最低打到止损、收盘拉回，成交在档位，收益率等于止损比例（滑点为 0 时）
- [x] 测试：低开穿过止损，成交在开盘
- [x] 测试：最高摸到止盈、收盘吐回，成交在止盈档位
- [x] 测试：同一天两边都打到、开盘在中间，默认记成止损

位置：`investment.py` `_check_stop_loss` / `_check_take_profit` / `_check_protect_loss` / `_check_dynamic_loss` / `_resolve_exit_price`；`fill_matcher.py` `quote_exit`；`hfq_roi.py` `target_price`。
