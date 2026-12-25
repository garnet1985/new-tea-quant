# Tables（`tables`）

**模块：** `tables` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.2`

内置系统表的 schema 与 Model 定义仓库。运行时发现与注册由 `modules.data_manager` 完成；业务代码通过 `DataManager.get_table` 按物理表名访问，不经过本目录的 Facade。

## 适用场景

- 查阅或修改 NTQ 内置 `sys_*` 表结构（列、索引、`storage_domain`、renew 用 `update_key`）
- 为数据源 renew / 回测新增领域表（须在对应领域子目录成对维护 `schema.py` + `model.py`）
- 理解表名、`storage_domain` 与用户自定义表（启用的 custom 模块 `tables/` 里的 `cust_*`）的边界

## 模块依赖

- 无（表 Model 运行时依赖 `infra.db.contracts.DbBaseModel`，由 `data_manager` 注入）

## 设计初衷

- **要解决的问题：** 把内置表定义从业务模块中剥离，统一发现路径与 `sys_` 命名，便于迁移 diff 与 renew 对齐。
- **明确不做：** 不提供模块级 Facade；不在此目录放用户自定义表；不替代 `DataManager` 的注册与建表编排。

## 改内置表

面向改内置表的维护者，不是写策略的人。本目录没有独立 settings。`storage_domain` 写在各表 `schema.py`，对齐 `infra.db` 的存储域；领域文件夹名不等于 `storage_domain`。

1. 查物理表名：打开对应目录的 `schema.py`，读 `schema['name']`（一律 `sys_` 前缀）。
2. 加列或改类型：只改 `schema.py`，走正式数据库迁移；读写字段变了再同步 `model.py`。
3. 新增内置表：在合适的领域子目录新建文件夹，成对放 `schema.py` 和 `model.py`（首个类继承 `DbBaseModel`），并补 `update_key`。
4. 运行时通过 `DataManager.get_table('sys_…')` 访问，不要跨模块 import 深层 `core/tables/.../model.py`（包内单测除外）。
5. 自定义表写在已启用 custom 模块的 `tables/`，表名 `cust_{kind}_*`，走 `DataManager` 的用户表入口，禁止 `sys_` 前缀，也不要写进 `core/tables`。

改 `schema['name']` 或主键属于破坏性迁移。助手和用户工具会拒绝直接改 `core/tables` 结构。

## 相关文档

- [公开约定](./API.md)
- [术语表](./glossary.yaml)
- [架构](./docs/ARCHITECTURE.md)
- [测试用例](./__test__/TEST_CASES.md)