# 测试用例 — K 线续传计划

**模块：** `modules.ntq_external` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

验证官网 K 线 handler 按周期收缺口。不连库，不访问官网。

| Case | 文件 | 说明 |
|------|------|------|
| `test_settings_group_by_id_and_term` | `test_kline_term_plan.py` | 配置按 id 和 term 分组，并声明三个周期 |
| `test_union_keeps_the_earliest_lagging_term` | `test_kline_term_plan.py` | 起点晚于终点的周期不进入并集，窗口从仍落后的最早一天开始 |
| `test_handler_rebuilds_one_job_per_stock_with_union_window` | `test_kline_term_plan.py` | 每只股票重建一条带 id 的任务，起止是该股仍落后周期的并集 |
