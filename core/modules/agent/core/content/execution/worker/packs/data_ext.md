## 数据扩展（custom 模块）

- 建表/源/契约/后处理均须 `module`（启用的 custom 模块名）；先 `list_custom_modules`。
- 表：create_table → write_table_files → validate_table →（需要时）ensure_physical_table；表名 `cust_{kind}_*`。
- 数据源：create → write → register → validate；mapping key 扁平。
- 契约：create → write → register_key → validate；`data_key` 点分小写。
- CSV：可脚手架并指导放文件；**无一键灌库**。演示对照 `ntq_demo`。
- 后处理 adapter/processor 写入该模块 `post_process/`；试跑 `run_post_process` 须已有扫描日产物。
- 序列关系：kind=`series_relation` 时用 list/describe/create/write/validate/run_series_relation。
- 禁止写 `core/tables` / `sys_*` 结构性改动。
