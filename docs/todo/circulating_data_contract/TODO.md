# Circulating Data Contract — Todo

**状态：** 方向已对齐；Phase 1 接口与改造 plan 待下一轮讨论  
**相关模块：** `data_contract`（主）、`data_manager`（去重）、`data_source` / `infra.db`（底层换物）

---

## 目标（已对齐）

创造一种 **可流通的业务数据契约**：只要使用它的名字（`DATA_KEY`），就能清晰知道 **怎么读、怎么写**；有 **标准格式可校验**；存储不绑死在数据库——文件、云接口等均可。自由度最大。

一句话：**`DATA_KEY` 是业务数据的一般等价物（货币）；不同 key 像不同面额，底层都具备「买 / 卖」能力。**

## 设计原则（已对齐）

1. **校验发生在契约边界，不下沉到存储。** 契约只规定数据的**标准形态**（内存中：字段、`unique_keys`、`time_field`、scope）与读写接口；DB 行 / CSV 列 / 云 API payload 等**存储格式**由 loader / saver 负责翻译。校验卡在「标准形态」这一层，才能既保证「写进来的都合法」，又允许「存哪里都行」。
2. **往返对称是可校验的前提。** `load` 吐出的形态必须与 `save` 吃进的形态一致（或有稳定映射），否则「标准格式可校验 / 可修复」不成立（见钉死点 4）。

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
- **contract 目前建在 DM 之上，非平级**：内置 loader（如 `data_contract/.../stock_kline/loader.py`）调用 `DataManager().stock.kline.*`，即 contract → DM domain service → `infra.db`。contract 尚未成为独立的业务数据门面。
- **infra.db 是合规的直接依赖目标**：`core/infra/db/docs/ARCHITECTURE.md` 明确调用方为 `modules / bff / userspace → Db 门面`，故 contract 直接依赖 `infra.db` 不破坏分层。

---

## 结论（拍板）

### 要做的

1. **先补流通契约（缺口，优先）**  
   - 强制：`load` / `load_batch`  
   - 可选：`save` / `save_batch` / `save_util(data, by_batch=False)`  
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
- 「标准可流通 contract 需要哪些基本要素」与「如何改造 `data_contract` 的具体 plan」→ **下一轮讨论**（见文末）。

### 仍须在设计里钉死的点（讨论 Phase 1 时带上）

1. **谁触发 save**：业务侧显式调用 vs 框架自动；勿与 `fill_in_data` / `until` 糊在一起。  
2. **PIT 与 save**：默认写回完整物化，还是当前 PIT 可见窗口。  
3. **系统 key 写策略**：接口可对等；系统 key 默认不实现 / `NotImplemented`。  
4. **往返 shape**：`load` 吐出 ≈ `save` 吃进（或另有稳定映射），否则「标准格式可校验 / 可修复」不成立。  
5. **业务 vs 非业务** 划分表（去重阶段必须有；Phase 1 可先约定 userspace key 即可）。  
6. **契约准入标准**：什么样的数据够格升为流通 contract（如被 ≥2 个消费方使用 / 用户显式声明复用 / 有稳定 schema），避免流水线临时中间产物也升级成契约、导致 contract 膨胀。

---

## 两阶段

| 阶段 | 内容 | 性质 |
|------|------|------|
| **Phase 1** | 建立可流通数据契约：能读能写（补能力） | **缺口** |
| **Phase 2** | DM 与通用数据契约重复职责交还契约；边界更清晰 | **优化 / 去重** |

**Phase 1 完成标志：** 用户只靠一个 `DATA_KEY` 即可完成「读 → 加工 → 写回」，不必在 strategy/tag 里手搓 Model/路径。

**Phase 2 迁移原则（去重时遵守）：** 增量闭环、不打包——逐个 DM domain service 迁移（先把领域逻辑搬进 contract loader，DM 旧方法保留为薄 shim 调 contract，测试绿后再删 shim），每服务独立合并。目的是保持运行时接口契约稳定，避免大爆炸重构导致链路断裂、迁移无法收敛。

---

## 下一步（未开写）

- [ ] 讨论：**标准可流通 contract 的基本要素**（元数据、shape、load/save 契约、校验、scope 等）  
- [ ] 据此写出：**改造 `data_contract` 的 plan**（接口、DEC、系统 key 策略、userspace 模板、测试）  
- [ ] Phase 1 落地后再单开 Phase 2 去重范围（DM domain → contract）

---

## 相关文档（现状，改造时对齐）

- `core/modules/data_contract/docs/ARCHITECTURE.md`  
- `core/modules/data_contract/docs/DECISIONS.md`  
- `core/modules/data_contract/docs/CONCEPTS.md`  
- `core/modules/data_manager/docs/ARCHITECTURE.md`
