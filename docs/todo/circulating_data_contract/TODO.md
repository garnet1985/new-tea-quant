# Circulating Data Contract — Todo

**状态：** Phase 1 **已完成**（见 [PHASE1_PLAN.md](./PHASE1_PLAN.md)）；Phase 2 **双轨对齐**（见 [PHASE2_PLAN.md](./PHASE2_PLAN.md)）  
**相关模块：** `data_contract`（主）、`data_manager`（上交）、**strategy / tag**（换币重点）、`data_source` / `infra.db`

---

## 目标（已对齐）

创造一种 **可流通的业务数据契约**：只要使用它的名字（`DATA_KEY`），就能清晰知道 **怎么读、怎么写**；有 **标准格式可校验**；存储不绑死在数据库——文件、云接口等均可。自由度最大。

一句话：**`DATA_KEY` 是业务数据的一般等价物（货币）；不同 key 像不同面额，底层都具备「买 / 卖」能力。**

## 设计原则（已对齐）

1. **校验发生在契约边界，不下沉到存储。** 契约只规定数据的**标准形态**（内存中：字段、`unique_keys`、`time_field`、scope）与读写接口；DB 行 / CSV 列 / 云 API payload 等**存储格式**由 loader / saver 负责翻译。校验卡在「标准形态」这一层，才能既保证「写进来的都合法」，又允许「存哪里都行」。
2. **往返对称是可校验的前提。** `load` 吐出的形态必须与 `save` 吃进的形态一致（或有稳定映射），否则「标准格式可校验 / 可修复」不成立（见钉死点 4）。
3. **松散 schema（loose schema）。** 契约 schema **只用于 validate**：声明**必要字段 + 格式**；多出来的字段一律放过。不是 DB 那种闭集列定义。  
   **但「必要」要对齐消费者：** core（strategy / BE / 可交易性）按名硬读的字段必须写进对应 `schema.py`（见 general_market_support 薄硬约定：K 线 OHLC+`pre_close`+`volume`、股票列表 PIT 字段、日历 `date`/`is_open`、ST 区间等）。宏观等仅转发钩子的 key 可只定主键。
4. **`meta.unique_keys` 强制非空。** 与 `DATA_KEY` 不是一回事（见下「基本要素」）；行级幂等 / 去重 / 校验主键必须在 declaration 里写明。

---

## 基本要素（讨论中 · 已拍板部分）

### 名词澄清

| 词 | 是什么 | 是否强制 |
|----|--------|----------|
| **`DATA_KEY`** | 契约种类名（如 `stock.kline.daily`）——通货面额 | 是（身份） |
| **`unique_keys`** | 行级主键字段列表（PER_ENTITY 分区内如 `["date"]`；GLOBAL 扁平等可能含实体字段） | **是（meta 非空）** |

二者不要混用：key 标识「哪一种数据」；`unique_keys` 标识「一行如何唯一」。

### 必须具备

1. **身份**：`DATA_KEY` + 可 discovery 注册；签发后有 `contract_id`
2. **语义轴**：`scope`（GLOBAL / PER_ENTITY）× `type`（TIME_SERIES / NON_TIME_SERIES）；PER_ENTITY 须 `list_data_key`
3. **标准形态（canonical payload）**
   - 外壳：**行式**（列式仅作视图）。GLOBAL → `list[dict]`；PER_ENTITY → `dict[entity_id, list[dict]]`
   - **`unique_keys`：强制非空**
   - **松散字段契约**：必要字段 + 格式；多余字段不拒
   - TIME_SERIES：稳定时间字段约定（如 `base_time_field`）
   - **PER_ENTITY 行内不重复实体 id（已拍板）：** 实体身份只在外层 key；行 dict **不必**再带 `entity_id` / `stock_id`。`unique_keys` 为 **分区内**主键（如 K 线用 `["date"]`，完整唯一 = 外键 entity + unique_keys）。扁平化（`to_df` / 落单表）时再注入实体字段。GLOBAL 多实体扁平面仍须行内带实体字段。
4. **流通 IO**：与 load 对称——强制接口位 `load`/`load_batch` 与 `save`/`save_batch`；load 必实现，save 实现可选；未实现须明确失败。**不**另设 `save_util`。save：显式写入本次传入的全部数据，**upsert**（见上「已钉死」）
5. **边界校验**：`validate_payload`（load 后 / save 前），按松散 schema + `unique_keys` 卡关

### 非必须（实现细节）

存储后端（DB / 文件 / 云）、DM、具体表名、系统 key 是否实现 save。

### Schema 松紧（已拍板）

- Phase 1：**松散 schema**——必要字段 + 格式用于 validate；多字段不管。
- 不做「每个 key 闭集列清单」；引擎硬消费字段仍可通过该 key 的必要字段表表达（仍是松散：只要求这些在，不禁多）。

---

## 问题从哪里来

| 方向 | 现状 |
|------|------|
| 任意存储 → 可声明注入的 `DATA_KEY` | 容易：userspace 可扩展 contract `load` / `load_batch` |
| 加工后的业务数据 → 按同一 key 写回可复用存储 | **缺口**：只能在 strategy/tag 里手搓表 / Model / 路径，难维护 |

缺口不在「约定口号」，而在 **框架缺少以 `DATA_KEY` 为身份的写回能力**。

## 现状锚点（去重的事实依据）

以下为当前代码事实，是 Phase 2「去重」之所以必要的依据，改造时不得与现状相悖：

- **策略 / 回测实际混用 contract 与 DM**：用户声明数据走 contract（`StrategyDataResolver` → `ContractIssuer`），但引擎内部基础数据（K 线、日历、股票元信息等）直连 `DataManager`（详见 `core/modules/strategy/docs/notes/BOUNDARY_NOTES.md`）。
- **contract 目前建在 DM 之上，非平级**：内置 loader（如 `data_contract/.../stock_kline/contract.py`）调用 `DataManager().stock.kline.*`，即 contract → DM domain service → `infra.db`。contract 尚未成为独立的业务数据门面。
- **infra.db 是合规的直接依赖目标**：`core/infra/db/docs/ARCHITECTURE.md` 明确调用方为 `modules / bff / userspace → Db 门面`，故 contract 直接依赖 `infra.db` 不破坏分层。

---

## 结论（拍板）

### 要做的

1. **先补流通契约（缺口，优先）**  
   - 强制：`load` / `load_batch`  
   - 可选实现：`save` / `save_batch`（与 `load` / `load_batch` 对称；无 `save_util`）  
   - `save` 实现完全由扩展方决定（可拆成多个文件 + 表、或云 API 等）；core 不规定后端  
   - 系统自带 contract **默认不实现 save**；系统写库仍可走底层（`data_source` → Model / `infra.db`）

2. **再去重（优化，后置）**  
   - 业务数据的 load/save 类能力以 contract 为流通面；contract 实现可直接依赖 Model / `infra.db`，不必经 DM domain service 转一手  
   - 把 DM 上与「业务数据分发」重复的职责交出来，统一用契约完成  
   - **目的不是淘汰 DM**

### DM 怎么看（去重语境，非本专题目的）

| | 角色 |
|--|------|
| **Contract** | 业务数据通货：按 `DATA_KEY` 在策略 / 标签 / userspace / 业务面流通 |
| **DM + Model / `infra.db`** | 更底层的「以物换物」：表发现与绑定、非业务数据读写、以及 loader/`save`/renew 内部需要的原语 |

- DM 原本若被理解成「业务数据分发柜台」，会得出「淘汰 DM」——那是误判。  
- 最终目的与 DM 如何变形关系不大；重叠处去重即可。  
- DM 预期收缩方向（后置）：非业务数据读写 + 其它既有/清算类能力；业务数据不再以 DM domain service 为通用柜台。

### 明确不做 / 不抢跑

- 不把「一切 DB 访问」强制走 contract（未声明的编排内部、renew 管线等仍可直接用底层原语）。  
- Phase 1 不借机拆光 DM；先让货币有回笼。  
- 具体改造步骤见 [PHASE1_PLAN.md](./PHASE1_PLAN.md)。

### 已钉死（Phase 1）

1. **谁触发 save（已拍板）：** **调用方显式调用**（strategy / tag / 系统功能如 data_source 等都可能触发）。框架 **不** 因 `fill_in_data` / `until` 自动 save。  
2. **系统 key 写策略（已拍板）：** 系统自带 contract **现阶段不实现 save**；接口可留位。若以后迁 DM 业务写路径再议系统 key 是否实现。  
3. **与 `until`（PIT）的关系（已拍板）：** save 与 PIT 无关。PIT 只约束读侧可见性，见下「PIT 是什么」。  
4. **save 语义与 load 对称（已拍板）：** 与 `load` / `load_batch` 一样，是对**本次显式给定的那批数据**整份操作——`save` / `save_batch` **显式写入调用方传入的全部行**，语义为 **upsert**（按 `unique_keys`〔+ PER_ENTITY 外层 entity〕对齐插入或更新）。不是增量脏写框架，也不是按 PIT 窗口自动截取。未出现在本次 payload 里的已存行：**默认不删**（upsert ≠ 区间 replace/sync delete；若要删另议 API）。
5. **松散 schema 声明（已拍板）：** 契约带 **fields 级信息**（复用 tables 的 field dict 习惯：`name` / `type` / `length` / `isRequired` / `nullable` / `description` 等），便于 validate 自动化。落点二选一或并存：`declaration` 内 `schema` 字段，或同包 **独立 `schema.py`（建议与 tables 对称、字段多时更清晰）**。只校验列出的必要字段；多字段放过。契约 schema ≠ DB 表 schema（无强制 `storage_domain` / indexes；PER_ENTITY 行内不要求实体 id 字段）。
6. **上层 save API 只传数据（已拍板）：** `save` / `save_batch` 调用面只收 payload（+ 与 load 对称的运行 params）。需要的 **saver 配置**（路径、表名、云 endpoint 等）放在 **declaration 层**（如 `meta.saver` / `saver_config`），由 save 实现读取；不塞进每次调用参数。无 `save_util`。
7. **TIME_SERIES 时间字段显式必填（已拍板）：** `base_time_field`（或等价 meta 字段）对 TIME_SERIES **显式必填**，不靠隐式默认 `"date"`。
8. **fields 与 tables 同构、不单开 module（已拍板）：** 共用 field dict 约定；行校验帮手进 `infra`（靠近现有 fields）；整包 Schema **不**抽成独立 business module。升格 `infra.schema` 仅当多处强依赖再议。

### 仍可后置（不挡 Phase 1）

- **业务 vs 非业务** 划分表（Phase 2）。  
- **契约准入细则**（Phase 1：userspace 自建即准入）。  
- **按区间 replace / sync delete**（默认只要 upsert）。  
- 系统 key 实现 save；DM domain 迁入 contract。

### PIT 是什么（名词）

**PIT = Point-In-Time（时点可见性）。**  
在本模块里就是 TIME_SERIES 契约的 `until(as_of=...)`：回测推进到某日时，只让你看到该日及以前的数据，避免「未来函数」。  
它是 **读侧滤镜**，不是存储版本号；与 save 无关——除非有人误把「当前滤镜后的窗口」当成要落盘的全集。

---

## 两阶段

| 阶段 | 内容 | 性质 |
|------|------|------|
| **Phase 1** | 建立可流通数据契约：能读能写（补能力） | **缺口** |
| **Phase 2** | **顺序：** (A) contract loader 离 DM domain → (Prune) 删无调用的已上交 API → (B) 按残留业务 API 清散落调用 | **上交 → 剪枝 → 换币** |

**Phase 1 完成标志：** 用户只靠一个 `DATA_KEY` 即可完成「读 → 加工 → 写回」，不必在 strategy/tag 里手搓 Model/路径。

**Phase 2 总顺序（已拍板）：**

1. **Track A：** 全部系统 contract loader 从「经 DM domain」改为直接操作表（`get_table` / Model）；领域加载逻辑上交 contract。  
2. **Prune：** 清理已上交且全仓无调用的 DM 业务 API。  
3. **Track B：** 以 DM **仍残留的业务数据 API** 为清单，逐个把 strategy/tag/bff 等直连改为 `ContractIssuer` / `DATA_KEY`。

细节见 [PHASE2_PLAN.md](./PHASE2_PLAN.md)。

---

## 下一步

- [x] 讨论基本要素（松散 schema / unique_keys / 外壳 / save 语义等已拍板）  
- [x] Phase 1 挡接口的钉死点（schema 声明、saver 配置在 declaration、时间字段必填）  
- [x] 写出：**改造 `data_contract` 的 plan** → [PHASE1_PLAN.md](./PHASE1_PLAN.md)  
- [x] 按 plan 实施 Phase 1 A→D（核心能力）  
- [x] E：系统 key `schema.py` + 分区内 `unique_keys` + `entity_keys` 剥行 + 完整 `validate_payload`（0.x 硬切）  

- [x] Phase 2 顺序拍板 → [PHASE2_PLAN.md](./PHASE2_PLAN.md)（A → Prune → B）  
- [x] Track A：系统 contract loader 全部 invert（经 `get_table` / `_kline_qfq_io` / `_tag_io`）  
- [x] Prune 首轮：删 indicators/moneyflow 服务 + kline adj CRUD（零外部调用）；残留 API → B 清单见 PHASE2  
- [x] Track B：strategy kline 三处 → `helpers/kline_contract.py`  
- [x] Track B：strategy `StockMetaHelper` → `stock.list` + `stock.sw_industry`  
- [x] Track B：bff chart / agent `preview_data_rows` kline → `stock.kline.*`  
- [x] Track B：bff ST/finance/GDP layers + portfolio `macro.shibor`  
- [x] Track B：bff `query_stock_status` + decision `_default_name` + ds list 依赖  
- [ ] Track B：tag 写路径（另议）  
- [x] Prune 二轮：删 DM macro/sw service、corp_fin/st、index 行读；保留 list.filter / kline 原语 / tag 写 / calendar / index.sync
- [ ] （可选）Prune 二轮：macro/index/sw 已无外部调用的空方法

---

## 相关文档（现状，改造时对齐）

- `core/modules/data_contract/docs/ARCHITECTURE.md`  
- `core/modules/data_contract/docs/DECISIONS.md`  
- `core/modules/data_contract/docs/CONCEPTS.md`  
- `core/modules/data_manager/docs/ARCHITECTURE.md`
