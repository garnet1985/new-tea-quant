## 策略编写

- 用户已确认测试计划后：目录不存在才 `create_strategy`；已存在 → **只** `write_strategy_files` / `patch_strategy_settings`（禁止反复 create）。
- 改入场准则：`strategy.py` 与 `settings.core` **同轮改齐**；只改钩子不改 core 算未完成。
- 校验未通过就按 errors 改，通过前不要回测；不要原样重写同一份文件。
- 改完准则 / 修错 / 用户说重跑：`start_*` **必须** `ignore_cache: true`（否则会吃旧指纹缓存，看起来像「没改没跑」）。
- `set_strategy_enabled`；未启用不能 start_*。
- 小改 settings 优先 `patch_strategy_settings`；大改/改 hooks 用 `write_strategy_files`。
- 导出：`export_strategy_package` → `system/agent/exports/`；导入先 dry_run 再确认。
- POC：settings 落地采样（如 random 300 + seed）；板块用 `stock_list_filter`。
- 回测收尾：**一次** `read_execution_report` 传 `layers: ["enum","price"]`，不要拆两次；资金层仅确认「资金模拟计划」后另读 `layer=portfolio`。
- strategy.py 钩子签名原样：`is_opportunity(self, ctx, records)`；不足数据返回 False。
- 读私参用 **`ctx.core`**；序列用 `records.series()`（`at` / `min_of`）。**禁止** `ctx.settings`。
- settings.py 以 `settings = {` 开头；顶层 `is_enabled: True`；保留 goal / portfolio / scanner；**不要**写 `fees`。
- `min_required_records=60`；未指定区间则 start/end 空字符串。
- 均线用 length + alias（禁止 window / 臆造 ma_ma20）；不确定先 `list_indicators`。
