# 期末未平仓

**状态：** 未做（2026-12-15）。  
**模块：** `core/modules/strategy` 的报告契约。FED 只按契约展示。  
**约定：** 按下面顺序做。做完勾掉。口径补 strategy `docs/DECISIONS.md`。本分支 strategy 已是 0.6.2，只加 changelog，不再升号。

未完成不进总成绩。它回答的是「拿到回测结束那天，账上还剩什么」，不是「这些交易赢了还是输了」。

---

## 已拍板

1. **已平仓：** 有退出日，且退出原因不是样本边界（`simulate_end`、`enumeration_end`、`backtest_end`）。`max_holding` 算已平仓。胜率和收益率分布用同一批。
2. **期末未平仓：** 已经进场，到样本最后一天还没有这笔退出。样本结束时写盯市快照，不写成卖出。
3. **快照不进** 胜率、平均收益率、持有天数、盈亏结构、年化、换手。
4. **投资模拟的总资产、总收益率、夏普继续含这笔盯市**（那是账户）。总收益率旁写明含未实现。
5. **三份报告在总成绩下面各加一块「期末未平仓」。** 总成绩里不再放「未完成持仓数」和「机会完整度」。

---

## 1. 一条分界，一张盯市快照

`RoiDistribution.counts_as_closed_trade` 已把样本边界排除在胜率外。收益率分布仍把 `max_holding` 和样本边界一起算成截断丢掉。机会盘点用 `lifecycle == complete` 算完成，平均持续天数只要有 `holding_days` 就计入。价格回测把同一个未平仓数存成 `total_open_investments` 和 `total_unfinished_investments`。

样本结束时给未平仓写快照，字段进报告行，不写 `exit_date` / `exit_reason`：

- 盯市日、盯市价、剩余股数、盯市盈亏、已持有天数
- 价格回测按信号层一股口径估
- 投资模拟用账户剩余股数和最后收盘价，与净值曲线同一笔数

- [ ] 已平仓 / 期末未平仓只留这一条分界；`max_holding` 留在已平仓
- [ ] 未平仓行带盯市快照，不写成卖出
- [ ] 去掉重复的未平仓计数字段，只留一个

位置：`price_metrics.py` `counts_as_closed_trade` / `RoiDistribution.compute`；`investment.py` 样本结束；价格与机会盘点的结果行；`portfolio` `daily_mtm.py`。

---

## 2. 成绩里漏进来的分母

价格回测「每笔平均盈利」用已平仓利润，除以含未平仓的总笔数。机会盘点平均持续天数会把没有退出日的行算进去。

- [ ] 「每笔平均盈利」只除已平仓笔数
- [ ] 机会盘点平均持续天数只统计有退出日的机会
- [ ] 胜率、平均收益率、收益率分布、年化的分母都是已平仓

位置：`price_factor/report_manager/overall_report.py` `build_from_scan`；`enumerator/.../opportunity_metrics.py` `TimingDispersion.compute`。

---

## 3. 报告上的「期末未平仓」

三份报告同一块，放在总成绩下面。总成绩里拿掉「未完成持仓数」和「机会完整度」。

| 行 | 机会盘点 | 价格回测 | 投资模拟 |
| --- | --- | --- | --- |
| 笔数 | 未平仓 / 全部入场，和占比 | 同左 | 同左 |
| 拿了多久 | 仍持有天数的中位数、最长 | 同左 | 同左 |
| 盯市结果 | 不报钱 | 盯市涨的几笔、跌的几笔、中位盯市收益率。标明未成交 | 未实现盈亏金额，以及它占最终总资产的比例 |

短表按盯市盈亏排序。点股票沿用现有 K 线；K 线上只有买入，没有假卖出。投资模拟逐笔表已把未平仓标成「未平仓」，保留，并加上「只看未平仓」。

不给未平仓做年化，不放进赢亏次数。

- [ ] 三份 `overall_report` 增加这块的字段
- [ ] 机会盘点、价格回测、投资模拟的总成绩不再展示完成度 / 未平仓笔数
- [ ] FED 三份报告各加「期末未平仓」
- [ ] 投资模拟总收益率注明含未实现；逐笔表可只看未平仓

位置：三份 `overall_report.py`；`core/ui/fed/src/containers/strategyReport/` 下 `opportunityEnumerateReport.js`、`priceFactorReport.js`、`capitalAllocationReport.js`、`portfolioTradeLifecycleTable.js`。

---

## 4. 命令行和助手

成绩后面加一行，例如：期末未平仓 12 笔，盯市 −1.2%，未计入胜率。助手读报告时用同一句，不要把未平仓算进胜率。

- [ ] CMD `present` 在成绩后加这一行
- [ ] 助手摘要与成绩分句，不把未平仓写进胜率

位置：三份 `overall_report.py` 的 `present`；`core/modules/agent/core/infra/present/`。
