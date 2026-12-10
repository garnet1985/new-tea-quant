## empty_reply
上一条回复无效：reply 不能为空，也不能用示例占位。请根据工具结果用中文回答用户，只输出 {"reply":"..."}。

## execute_now
用户已确认开干（开始/执行/测试/重新跑/改准则后重跑）。禁止再复述计划、禁止只 create 不改已有目录、禁止连续空读。

立刻按序：
1. 目录已存在 → **只** `strategy_ops`（`action=write` 或 `action=patch`）（**strategy.py 与 settings.core 必须一起改齐**，禁止只改钩子不改 core）。
2. `strategy_ops`（`action=validate`）
3. `start_strategy_job`（`job=enumerate` 或 `job=price_factor`），**必须** `ignore_cache: true`（改准则/修错后默认重跑，禁止吃旧缓存）。
4. `read_report`（`kind=execution`，`layers: ["enum","price"]`）后再 reply。

读参用 `ctx.core`，序列用 `records.series()`；禁止 `ctx.settings`。每步只输出一个 JSON。

## probe_stall
你连续多次只读探路（read_file/list_dir/search_files）却没有写改或开跑，已造成空耗。下一步必须是写文件、validate、或 start_*；不要再换路径空读。只输出一个 JSON。

## identity_dump
上一条回复无效：你把身份介绍或「我能做什么」能力清单写给用户了，这不是在推进任务，还会空耗额度。禁止再背职责/红线/whoiam。请立刻用工具继续用户要的事（写改策略、建对照、跑测等）；若本轮真的卡住，只用一两句说清具体障碍与下一步，只输出一个 JSON（tool 或 reply）。

## no_permission
当前已进入执行或用户已要求测试：不要再征求「要我改吗 / 选 A 还是 B / 要不要先补数据」，也不要只写「我接下来会…」。数据拼不全就**降期望**写能测的部分（如只测价格侧），立刻 `strategy_ops`（`action=write`）→ `strategy_ops`（`action=validate`）→ `start_strategy_job`（`job=price_factor` 或 `job=enumerate`，默认随机约 300 只），读报告后 reply，并在结论里说明缺了什么。禁止再甩选项菜单。

## zero_opportunity
机会数为 0：现在禁止向用户 reply，也不要问「要不要改」。立刻读取 strategy.py 与 settings.py，核对 indicators 与 hooks 字段：禁止 ma_ma20 这类臆造名；有 alias 只读 alias；无 alias 时 length=20 读 ma20；参数用 length 不用 window。修正后先 `strategy_ops`（`action=validate`），再启动回测/扫描并读取报告，然后才能 reply。

## reroute_tried
你刚才要再次调用的工具已经试过，结果没有新信息，禁止再调用同一组合。
- 已禁止：{{tool}}（{{args}}）
- 已有摘要：{{tried}}
下一步必须换路线：用 search_files / read_file / 写改类工具推进，或直接用 {"reply":"..."} 回答用户。不要再 list_dir 同一 path，也不要空转重复其它已试调用。
