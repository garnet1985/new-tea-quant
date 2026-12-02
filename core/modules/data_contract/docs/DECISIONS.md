# Data Contract — 设计与决策

**模块：** `modules.data_contract` · **版本：** `0.5.1`

**最低支持核心版本：** `>=0.5.0`

本文记录声明式取数模块的设计目标、方案思路与拍板决策。API 以根目录 [API.md](../API.md) 为准，名词见 [CONCEPTS.md](./CONCEPTS.md) / [glossary.yaml](../glossary.yaml)。
相关：[ARCHITECTURE.md](./ARCHITECTURE.md)

---

## 设计目标

提供一套可扩展的数据声明到数据加载的契约，实现回测过程中的声明式数据注入：上层只声明需要什么数据，由模块把声明翻译成实际加载。声明式数据保证可追踪、可缓存、可校验；用户可扩展数据源而不改 core。

## 方案与思路

- **单一门面**：包根仅导出 `ContractIssuer`；推荐静态入口 `ContractIssuer.issue(key, entity_ids=…, runtime=…, fill_in_data=…)`；首次 `issue` / 类方法会自动 discovery，实例路径可显式 `discover()`（见 DEC-01）。
- **契约三层**：声明分 meta（声明期 key、type、scope、contract、`list_data_key` 等）、runtime（签发后 entity_ids、时间窗等参数）、specific（契约特有扩展字段）三层；时序句柄为 `BaseTimeSeriesContract`，`until(as_of)` 推进内置 `CursorState`（见 DEC-02）。
- **Scope 二分**：GLOBAL 共享一份数据（`fill_in_data` → `meta.contract.load`）；PER_ENTITY 须 `entity_ids`，单实体 `load`、多实体优先 `load_batch`；`meta.list_data_key` 指向 PER_ENTITY 所属宇宙的 GLOBAL list（如 `stock.kline.daily` → `stock.list`）（见 DEC-03）。
- **系统 key 与 userspace 扩展并存**：系统 key 在 `core/data_contracts/data_keys.py` 的 `SYS_DATA_KEY`，经 `contracts.DATA_KEY` 暴露；用户扩展经 userspace `data_keys`（`USER_DATA_KEY`）+ `data_contracts/<key>/`，discovery 合并进可用 key 集（见 DEC-04）。
- **应用层边界**：settings 声明的 `required_data` / extras 走 contract；编排用股票池 / 日历等（未声明）可由应用直调其它服务，一旦写入 extras 则走 contract（见 DEC-05）。

---

## DEC-01：包根仅导出 ContractIssuer；类型走 contracts

**是什么：** 包根 `__init__` 只导出 `ContractIssuer`。跨模块类型与基类（`DATA_KEY`、`BaseContract`、`ContractType` 等）从根目录 `contracts.py` 导入——userspace / agent 脚手架可继承基类，**禁止**深导入 `core.data_contracts.*` / `core.discovery.*`。

**为什么选它：**

- 单一运行时门面 + 明确契约包，调用面仍收敛
- userspace 扩展需要合法基类，不能假装「基类永不导出」

**放弃了什么：**

- **包根再导出基类：** 与「只认 ContractIssuer」冲突
- **深导入内部 contract 实现类：** 破坏边界

---

## DEC-06：discover 贯通 user_space_path 并同步类缓存

- **采用：** `_load_user_data_keys` / `_discover_user_declarations` 使用传入根路径；实例 `discover()` 结束写回 `_declarations_cache`。
- **理由：** `reload(user_space_path=…)` 与 API 一致；避免 `issue`/`is_global`（类缓存）与 `get_declaration`（实例）分叉。
- **影响：** 本分支版本已为 `0.4.4`，不另升号。

---

## DEC-02：契约三层：meta / runtime / specific

**是什么：** 契约声明分三层——meta（声明期 key/type/scope/contract）、runtime（签发后 entity_ids/时间窗）、specific（契约特有扩展字段）。

**为什么选它：**

- 声明与运行时参数分离，meta 可静态校验
- specific 允许个别契约扩展字段而不污染通用结构

**放弃了什么：**

- **扁平单层：** 所有字段平铺 — 声明与运行时混杂，校验困难

---

## DEC-03：Scope 二分：GLOBAL vs PER_ENTITY

**是什么：** 契约 scope 只有两种——GLOBAL（共享一份）与 PER_ENTITY（按实体各一份）。

**为什么选它：**

- 覆盖当前所有数据访问场景：宏观 / 日历是 GLOBAL，K 线 / 财报是 PER_ENTITY
- 二分简单明确，新增 scope 需强理由

**放弃了什么：**

- **支持自定义 scope：** 如 PER_INDUSTRY / PER_DATE — 当前无需求，过度设计

---

## DEC-04：系统 key 与 userspace 扩展并存

**是什么：** 系统契约在 `core/data_contracts/<key>/`，用户扩展在 `userspace/data_contracts/<key>/`；discovery 合并进可用 key 集。

**为什么选它：**

- 用户可扩展数据源而不改 core
- 系统契约作为内置默认，开箱即用

**放弃了什么：**

- **仅系统契约：** 用户无法扩展 — 数据源接入必须改 core，违背插件化原则

---

## DEC-05：应用层边界：settings 声明走 contract，未声明直调

**是什么：** settings 里 `required_data` / extras 声明的数据走 contract；编排用股票池 / 日历等未声明的可由应用直调其它服务。

**为什么选它：**

- 声明式数据保证可追踪、可缓存、可校验
- 编排逻辑（如枚举器自己需要股票列表）不属于策略数据，不应强制走 contract

**放弃了什么：**

- **一切数据访问走 contract：** 统一但僵化 — 编排内部数据访问也走 contract 会引入不必要的抽象层

---

## DEC-07：流通 IO — 可选 save/save_batch，与 load 对称

**是什么：** `BaseContract` 增加与 `load` / `load_batch` 对称的 `save` / `save_batch`（无 `save_util`）。调用方显式传入本次要落盘的全部行，语义为 **upsert**（按 `unique_keys`；PER_ENTITY 外加外层 entity）；未出现在 payload 中的已存行默认不删。上层 API **只传 data**（+ 与 load 对称的运行 params）；静态写回配置放 declaration `meta.saver`。系统自带 contract **不实现** save。校验用松散 schema（tables 同构 `fields` / 同包 `schema.py`），多余字段放过；`fill_in_data` 与 `save` 均走 `validate_payload`。

**PER_ENTITY 行形（硬切）：** `meta.entity_keys` 必填；`fill_in_data` / `save*` 剥掉行内这些字段；`unique_keys` 仅为**分区内**主键，且不得与 `entity_keys` 重叠。TIME_SERIES 强制 `base_time_field`。0.x **不**保留「行内仍带 stock_id」的旧形状。

**松散 ≠ 省略硬消费字段：** schema 允许多字段，但 strategy/BE/可交易性按名读取的字段必须列入对应 `schema.py`（K 线：`open/high/low/close/pre_close/volume`；列表：`id/name/list_status/list_date`；日历：`date/is_open`；ST：`st_level/start_date` + 可选 `end_date`）。仅转发钩子的 key 可只定主键。

**为什么选它：**

- 补「按 DATA_KEY 写回」缺口，避免业务代码手搓 Model/路径
- 与读对称，学习成本低；存储后端仍由扩展决定（文件 / 表 / 云）
- 实体身份只在外层 key，减子进程内存冗余

**放弃了什么：**

- **save_util 分派器：** 多余一层，打破与 load 的一一对应
- **框架自动 save / 按 until 窗口落盘：** 与显式调用、PIT 读滤镜职责冲突
- **系统 key 实现 save / 抽独立 schema module：** 后置；fields 校验帮手放在 `infra.db` fields 邻近
- **PER_ENTITY 行内重复实体 id 的兼容：** 直接剥掉，不留旧字段

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
- 专题：[circulating_data_contract](../../../../docs/backlog/circulating_data_contract/TODO.md)
