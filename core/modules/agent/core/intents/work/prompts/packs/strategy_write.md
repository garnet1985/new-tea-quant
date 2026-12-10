## 策略编写

### 文档怎么来（固定注入 + 短目录）

- 系统已注入 **How-to 短目录**（`HOW_TO_INDEX.md`）与 **hooks 短卡**。
- 写盘契约以 hooks 短卡为准；换文只许用目录里的 `id`（不要整本吞 `USER_GUIDE.md`，会被截断）。
- validate / start 失败时：系统会 **LLM（失败则启发式）从短目录选一篇并注入正文**；按注入文改，禁止无视另开空读。

可选核对（通常不必在失败前狂读）：
1. `tpl_settings` / `tpl_strategy`（empty_strategy 模板）
2. `indicators` / `settings` / `ex_settings`（ma_cross 对照）

### 流程

- 用户已确认测试计划后：目录不存在才 `strategy_ops`（`action=create`）；已存在 → **只** `strategy_ops`（`action=write` 或 `action=patch`）（禁止反复 create）。
- create 后**不要整份重写 settings** 丢掉模板；只改 meta / indicators / stock_list_filter / sample。
- 改入场准则：`strategy.py` 与 settings 必要段同轮改齐。
- 校验未通过：按系统注入的 how-to 改；**禁止**原样重发同一份 write/validate。
- **硬门槛（validate / Strategy.find / start_* 同一套）**：
  - `strategy.py`：`class Xxx(StrategyHooks):`（禁止裸 `class Strategy:`）
  - 钩子名 **`is_opportunity(self, ctx, records)`**（禁止 `has_opportunity` / 无 `records`）
  - `is_enabled: True`；`meta.key`+`display_name`
  - `simulation.execution.mode` ∈ {entity_based, slice_based}
  - `data.base.data_key`（如 `stock.kline.daily`）与 `min_required_records`
- 改完 / 修错 / 重跑：`start_*` **必须** `ignore_cache: true`。
- validate 通过后立刻 `start_strategy_job`。
- 小改 settings 优先 `patch`；goal **门槛字段是 `ratio`**（止损负数如 `-0.1`），`exit_ratio` 只表示卖出仓位占比；禁止只写 exit_ratio、禁止自造 trigger/action。
- `market_id` 必须是 `china_a_stock` 等目录 id（**禁止 `CN` / `SSE`**）；详见 settings 短卡。
- POC：随机约 300 + seed；板块用 `stock_list_filter`。
- **开跑后必须** `read_report`（`kind=execution`，`layers: ["enum","price"]`）再 reply；后台已跑完也不许空转不读报告。
- 读参 `ctx.core`；**禁止** `ctx.settings` / `ctx.record_of_today`。
- **Records / Series（易错）**：
  - **禁止** `len(records)`；条数靠 `data.min_required_records`。
  - `s = records.series()`；`s.at("close")` / `s.mean_of("amount", 20)` / `s.crossed_above(...)`。
  - 禁止 `s.at(-1)`、`s.mean_of(-20)`。
