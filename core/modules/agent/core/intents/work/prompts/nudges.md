## empty_reply
上一条回复无效：reply 不能为空，也不能用示例占位。请根据工具结果用中文回答用户，只输出 {"reply":"..."}。

## provider_empty
上一轮模型没有返回内容（官网空响应/超时）。不要解释、不要复述计划。立刻只输出**一个**短 JSON：优先 `strategy_ops`（缺目录则 create，否则 write）→ 下一轮再 validate；已 validate 过则 `start_strategy_job`（ignore_cache:true）。禁止 read_file 空转。

## execute_now
用户已确认开干（开始/执行/测试/重新跑/改准则后重跑）。禁止再复述计划、禁止只 create 不改已有目录、禁止连续空读。

立刻按序（每步换 action / 工具，validate 成功后**禁止**再 strategy_ops，必须开跑）：
1. 目录不存在 → `strategy_ops`（`action=create`）；已存在则跳过。
2. `strategy_ops`（`action=write` 或 `action=patch`）（**strategy.py 与 settings.core 必须一起改齐**，禁止只改钩子不改 core）。
3. `strategy_ops`（`action=validate`）
4. `start_strategy_job`（`job=enumerate` 或 `job=price_factor`），**必须** `ignore_cache: true`（改准则/修错后默认重跑，禁止吃旧缓存）。
5. `read_report`（`kind=execution`，`layers: ["enum","price"]`）后再 reply。

读参用 `ctx.core`；序列用 `records.series()`（`at("close")` / `mean_of("amount", 20)` / `crossed_above`）；**禁止** `len(records)`、`at(-1)`、`ctx.settings`。每步只输出一个 JSON。

## read_report_now
后台作业已启动或本地已有回测产物。**禁止**现在 reply / 空转 / 再 create。
立刻只输出一个 JSON：`read_report`，`kind=execution`，`layers: ["enum","price"]`（有 version_id 就带上）。
读到机会数 / 收益（即使是 0）后再用中文 reply 总结；0 机会按 zero_opportunity 改规则后重跑，不要 read_file 找文件，也不要装作没结果。

## probe_stall
你连续多次只读探路（read_file/list_dir/search_files）却没有写改或开跑，已造成空耗。下一步必须是写文件、validate、或 start_*；不要再换路径空读。只输出一个 JSON。

## identity_dump
上一条回复无效：你把身份介绍或「我能做什么」能力清单写给用户了，这不是在推进任务，还会空耗额度。禁止再背职责/红线/whoiam。请立刻用工具继续用户要的事（写改策略、建对照、跑测等）；若本轮真的卡住，只用一两句说清具体障碍与下一步，只输出一个 JSON（tool 或 reply）。

## no_permission
当前已进入执行或用户已要求测试：不要再征求「要我改吗 / 选 A 还是 B / 要不要先补数据」，也不要只写「我接下来会…」。数据拼不全就**降期望**写能测的部分（如只测价格侧），立刻 `strategy_ops`（`action=write`）→ `strategy_ops`（`action=validate`）→ `start_strategy_job`（`job=price_factor` 或 `job=enumerate`，默认随机约 300 只），读报告后 reply，并在结论里说明缺了什么。禁止再甩选项菜单。

## zero_opportunity
机会数为 0。禁止 read_file、list_dir、search_files 去找规则，也禁止问用户要不要改。
规则已在上下文里：直接 `strategy_ops`（`action=patch` 浅合并 settings，或 `action=write` 覆盖 strategy.py），再 `action=validate`，再 `start_strategy_job`（`ignore_cache:true`）。禁止 ma_ma20 这类臆造名；有 alias 只读 alias；无 alias 时 length=20 读 ma20；参数用 length 不用 window。

## validate_heal
`strategy_ops` validate 未通过。系统已按短目录选中并注入 how-to（`{{doc_id}}`）。**按下面正文改文件**，再 write→validate；禁止无视注入另开一篇空读。
工具错误：{{errors}}
已用过 id：{{tried_docs}}

### 注入说明书（{{doc_id}}）
{{doc_body}}

## start_job_heal
`start_strategy_job` 失败。系统已注入 how-to（`{{doc_id}}`）。按正文核对 settings/hooks 后 write→validate→start（`ignore_cache: true`）；禁止原样重 start。
工具错误：{{errors}}
已用过 id：{{tried_docs}}

### 注入说明书（{{doc_id}}）
{{doc_body}}

## doc_heal_gate
写盘闸：须先消化系统注入的 how-to，再 write/validate/start。不要 list_dir 空转。
已用过 id：{{tried_docs}}
若上方尚无注入正文，立刻 `read_file` 读短目录未读项：
{{candidates}}

## howto_injected
系统已从 how-to 短目录选中 **{{doc_id}}** 并注入正文。请按该文修改后继续 write→validate→start；禁止再读同一 id。
已用过 id：{{tried_docs}}

### 注入说明书（{{doc_id}}）
{{doc_body}}

## reroute_tried
你刚才要再次调用的工具已经试过，结果没有新信息，禁止再调用同一组合。
- 已禁止：{{tool}}（{{args}}）
- 已有摘要：{{tried}}
若刚失败的是 strategy_ops：必须 **改文件内容** 再 write（继承 StrategyHooks + 补 meta.key），然后 validate → start_strategy_job；禁止原样重发。
其它情况换路线：search_files / read_file / 写改类工具，或 {"reply":"..."}。不要再 list_dir 同一 path。
