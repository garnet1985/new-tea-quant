# 回测正确性

**状态：** 五项都已接上（2026-12-15）。真实 `macro.lpr` 已核对，历史时点看不到数据末端利率。  
**约定：** 按下面顺序做。做完勾掉。有口径结论时补 strategy `docs/DECISIONS.md`。

常规逐股 K 线 `as_of`、财报按公告日、普通 `next_open`、止盈止损的 T+1，以及 qfq / hfq / raw 三层价格，这次不改。

---

## 已拍板

1. **默认股票池保持全市场**（`load_all_stocks`，含已退市）。扫描继续按扫描日滤在市。`list_status=L` 是用户显式过滤，会按今天的上市状态排除后来退市的股票；这不是默认 bug。
2. **期末默认盯市、不平仓、不进成交统计**（胜率 / 盈亏比 / 换手）。强平若保留，必须是显式选项：成交日用那根 K 线自己的日期，原因标 `simulate_end`，不计入胜率。涨跌停检查可以跳过，因为它是估值不是成交。
3. **同日事件：先卖后买。** 选仓和账户回放用同一套顺序。卖出资金当天可以再买。
4. **只有剩余股数为 0 才释放组合名额。** 部分卖出不释放。

---

## 1. 全局时序按当天截断（P0）

逐股契约走 `until(as_of)`。全局 `time_series` 是整段 `get_data()` 进共享内存，合并时不截断。`Records.field()` 读序列最后一行。`cheap_pe_lpr` 的 `macro.lpr` 会在历史每个月读到数据末端的利率。交易日历已按回测区间加载，宏观序列没有。

- [x] `time_series` 的全局数据走当天截断，并限制在回测区间内
- [x] 只有标明时间字段的序列才截断；股票列表等静态表整段注入
- [x] 回归：未来哨兵行在历史时点不可见（`test_global_pit.py`）
- [x] 用真实 `macro.lpr` 核对（2023-01-01..2025-12-31）：2023-02-01 看到 2023-01-20 的 3.65，2025-01-02 看到 2024-12-20 的 3.10，只有走到区间末日才看到 2025-12-22 的 3.0

位置：`global_entity_loader.py` `_load_global_data`；`as_of_slice.py` `slice_contracts`；enumerator `entity_based` / `slice_based` 的 `executor.py` 合并 `global_data`；`payloads.py` `Series.latest` / `Records.field`。

---

## 2. 组合持仓语义（P1，和第 3 条分开，本条先做）

选仓先卖再买并释放槽位（`enter_selection.py` `apply`）。回放把买入排在卖出前面（`pipeline.py` 排序 `0 if is_buy`），槽位或现金不够就 `skipped_buys`（`simulator.py` `_handle_buy`）。部分卖出时选仓 `held_entities.discard`，不看 `exit_ratio`。

- [x] 选仓和回放都改成先卖后买
- [x] 剩余仓位大于 0 时不释放名额（`exit_ratio` 累加，满 1 才清空）
- [x] 测试：同日卖 A 买 B，槽位为 1 时 B 能成交
- [x] 测试：A 卖出 50% 后，下一天不能因此多占一个名额

---

## 3. 期末盯市与部分持仓估价（P1，必须一起改）

`finalize` 用时间轴最后一天配可能更早的 `last_bar` 调用 `settle_incomplete`。`Investment.settle` 用 `price_model="close"`，`check_tradability=False`，`apply_liquidity=False`。这笔进入胜率。

`daily_mtm._hold_windows` 用「买入 +1、每笔卖出 −1」。减半卖出后窗口收到那天，剩余仓位沿用旧价。现在被期末强平盖住；期末改成保留持仓后会进入主链路。

- [x] 默认期末只盯市，不平仓，不进成交统计
- [x] 盯市窗口按剩余股数，部分卖出之后继续更新价格
- [x] 显式 `settle` 的成交日用 K 线当日；`simulate_end` 不计入胜率
- [x] `use_last_close` 同一天只进场，不记成买卖回合

位置：enumerator 两处 `executor.py` `finalize`；`investment.py` `settle`；`daily_mtm.py` `_hold_windows`。

---

## 4. Kelly 样本键与持有交易日（P2）

Kelly 的 `index_closed_rois` 只按 `investment_id` 分组。持仓索引用 `_lot_key(entity_id, investment_id)`。机会号在每只股票内部从 1 递增。

价格回测 `_calendar_holding_days` 是自然日，同时写入 `holding_days` 和 `holding_trading_days`。没有设置开关。`overall_report.py` 用 `250/365` 估交易日；`annual_return_in_trading_days` 的分母仍是自然日。

- [x] Kelly 已平仓样本键改为股票 + 机会号
- [x] `holding_trading_days` 用交易日历的开市日
- [x] 按交易日年化的分母用交易日持有长度

---

## 5. 回撤持续与 PIT 股票池（P3）

`capital_metrics.py` 在回撤低于 0.5% 时把持续天数清零。净值 100 → 90 → 99.6 → 100 会记成 1 天。

`stock_list_filter` 只有 area / industry / board / market / list_status。`filter_ids` 没有区间。`list_service.load` 已有 `period_start` / `period_end`。回测表达不了「这段时间里交易过的股票」。

- [x] 回撤持续算到重新回到前高；未收回的一段也计入
- [x] `data.stock_list_filter.period = pit` 时，回测只留区间内曾上市的股票
- [x] 默认全市场、扫描按扫描日在市，保持不动
