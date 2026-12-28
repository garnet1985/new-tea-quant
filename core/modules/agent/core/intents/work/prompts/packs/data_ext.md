## 数据扩展

- 默认写 `userspace/extension/`。要写进某个 custom 模块时，`module` 为该模块名；先 `list_custom_modules`。
- 表/源/契约写作只用 `data_ext_ops`（`resource` + `action`）。`ensure` 只用于 table；`register` 只用于 data_source / data_contract。表种类仍用 `kind`（data|map|…）。
- 表：`data_ext_ops` resource=table，action create → write → validate →（需要时）ensure；表名 `cust_{kind}_*`。只读 `list_data_tables` / `describe_data_table`。
- 数据源：resource=data_source，action create → write → register → validate；mapping key 扁平。只读 `list_data_sources`。
- 契约：resource=data_contract，action create → write → register → validate；`data_key` 点分小写。只读 `list_data_contract_keys` / `describe_data_contract`。
- CSV：可脚手架并指导放文件；**无一键灌库**。演示对照 `userspace/extension/tables/`。
- 后处理 adapter 写入 `adapters/`，processor 写入 `post_processors/`。只用 `post_process_ops`（`resource` + `action`）。adapter：create → write → validate；processor：create → write → validate →（需要时）enable；control：set_run / get_run，试跑 action=run 须已有扫描日产物。只读 `list_post_process_adapters` / `describe_post_process_adapter` / `list_post_process_processors` / `describe_post_process_processor`。
- 序列关系：kind=`series_relation` 时用 `series_ops`（action create → write → validate → run）。只读 `list_series_relations` / `describe_series_relation`。
- 禁止写 `core/tables` / `sys_*` 结构性改动。
