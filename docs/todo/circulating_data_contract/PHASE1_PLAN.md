# Phase 1 Plan — 可流通 Data Contract（读 + 写）

**状态：** Phase 1 **已完成**（含 E：系统 schema / entity_keys / 硬切校验）  
**依据：** 同目录 [TODO.md](./TODO.md) 已拍板结论  
**范围：** 补能力缺口；**不含** Phase 2（DM domain 去重 / 系统 key 实现 save）  
**主模块：** `core/modules/data_contract`（当前 `module_info.version` = `0.4.4` → 本分支落地时 **bump 一次** 至 `0.5.0` 建议，以 DEC 为准）

---

## 1. 目标与完成标志

**目标：** `DATA_KEY` 成为可流通业务数据通货——同名可知怎么读、怎么写；松散 schema 可校验；存储后端自由（表 / 文件 / 云由扩展实现）。

**完成标志：**

1. 基类具备与 load 对称的 `save` / `save_batch`（**无** `save_util`）；未实现时 **明确失败**（非静默）。
2. Userspace 模板可声明 `schema`（fields 同构 tables）+ 可选 `saver` 配置，并实现 save 走通「读 → 改 → upsert 写回」示例（文件或 cust 表任一即可）。
3. `validate_payload`：save 前必验；load/`fill_in_data` 后默认验。
4. 系统自带 contract：**不实现 save**；现有读路径回归绿。
5. DEC / CONCEPTS / API / USER_GUIDE 与 glossary 对齐「流通契约」表述。

---

## 2. 已锁定设计（实施不得偏离）

| 项 | 决定 |
|----|------|
| Payload 外壳 | GLOBAL：`list[dict]`；PER_ENTITY：`dict[entity_id, list[dict]]`（行式） |
| PER_ENTITY 行内 | **不**重复实体 id；`unique_keys` = **分区内**主键 |
| Schema | 松散；fields 与 tables field dict **同构**；多字段放过 |
| Schema 落点 | 优先同包 `schema.py`；短则可 declaration 内联 `schema` |
| `unique_keys` | meta **强制非空** |
| TIME_SERIES | `base_time_field`（meta）**显式必填** |
| 上层 save API | **只传 data**；saver 配置在 declaration（如 `meta.saver`） |
| 触发 | 调用方显式（strategy / tag / ds…）；不与 `fill_in_data` / `until` 自动绑定 |
| 语义 | 本次 payload **整份 upsert**；未出现行 **不删** |
| 系统 key | 接口留位，**不实现** save |
| fields 共用 | 校验帮手进 **infra**（靠近现有 fields）；**不**单开 business module |
| PIT/`until` | 只影响读；与 save 无关 |

---

## 3. 建议默认（实施时可微调，改则回写 TODO）

| 项 | 默认 |
|----|------|
| load 后校验 | 默认开启；允许 runtime/flag 关闭（若需要再加，默认先始终开启以简单） |
| 未实现 save | 抛清晰异常（建议专用或 `NotImplementedError`，消息含 key） |
| `meta.saver` | 自由 `dict`，core 不解释；仅实现方读取 |
| 系统 key schema 回填 | **渐进**：本 Phase 先强制校验逻辑 + userspace；系统 declaration 补 `schema`/`unique_keys`/`base_time_field` 可分批（至少修正 PER_ENTITY 的 `unique_keys` 语义文档；代码强制可先对 **新校验路径** 在缺 schema 时 warn 或仅验外壳+unique_keys） |
| 版本 | `0.4.4` → `0.5.0`（流通写能力为小版本能力跃迁；若分支已 bump 过本模块则只改代码不对再升号——遵守仓库版本规则） |

**系统 key 渐进策略（推荐）：**

- Phase 1a：基类 + loader 接口 + validate 外壳/`unique_keys`；无 schema.fields 时跳过字段级校验但不挡读。  
- Phase 1b：userspace 模板强制 schema；示例 contract 完整走通。  
- Phase 1c（可同 PR 或紧随）：系统 key 逐步补 `schema.py` / 修正 `unique_keys`（去掉 PER_ENTITY 行内实体字段）。

---

## 4. API 草图

### 4.1 Loader（`BaseDataContractLoader`）

```text
# 已有（保持强制）
load(params) -> Any
load_batch(entity_ids, params) -> Mapping[str, Any]

# 新增（默认未实现）
save(data, params: Mapping = ...) -> Any
save_batch(data_by_entity: Mapping[str, Any], params: Mapping = ...) -> Any
```

- `params`：与 load 对称的**运行参数**（时间窗等），**不是** saver 静态配置；静态配置来自 declaration `meta.saver`。
- 默认实现：`raise NotImplementedError(...)`。
- **不**提供 `save_util`：与 `load` / `load_batch` 一一对应即可。

### 4.2 Contract 实例

```text
validate_payload(data) -> None   # 失败抛错
save(data, **params)             # 与 load 对称：GLOBAL 全量 / PER_ENTITY 单实体
save_batch(data_by_entity, **params)  # 与 load_batch 对称
```

建议行为：

1. `validate_payload(data)`  
2. 读 `meta.saver` 注入 loader 可读上下文（或仅 loader 自己从 contract/declaration 取）  
3. 调 loader `save` / `save_batch`  
4. **不**自动改 `contract.data`（除非后续显式约定；Phase 1 默认：save 不回写内存缓存，调用方自行 `fill_in_data` 如需）

与 load 完全对称：`save` = 单次（GLOBAL 或 PER_ENTITY 单实体 + `entity_id`）；`save_batch` = 多实体 `Mapping[entity_id, list[dict]]`。

### 4.3 校验内容（`validate_payload`）

1. 外壳：按 scope 检查类型结构。  
2. `unique_keys`：非空；每行键齐全；分区内无重复（可选严格模式）。  
3. fields：对 `isRequired`（或约定必填）字段存在性 + 粗类型（复用 infra field 元数据）；**多余 key 放过**。  
4. TIME_SERIES：`base_time_field` 在 meta 且行内该字段可解析（按 field type）。

校验帮手：建议 `core/infra/...` 新增薄函数，例如 `validate_row_dicts(fields, rows, unique_keys=...)`，避免 contract 深耦 DDL。

---

## 5. 文件与改动清单

### 5.1 infra（薄）

- [x] 在现有 fields 邻近增加 **行列表校验** 帮手（无新 business module）。
- [x] 单测：必填缺失、类型粗检、多余字段通过、unique 冲突。

### 5.2 `data_contract` 核心

- [x] `base_loader.py`：`save` / `save_batch` 默认未实现。  
- [x] `base_contract.py`：`validate_payload`、`save` / `save_batch`；meta `schema` / `saver` / `base_time_field`。  
- [x] discovery：加载同包 `schema.py` 合并进 meta。  
- [x] Userspace validate：TIME_SERIES `base_time_field`；`unique_keys` 非空。  
- [x] 系统 loader：**不**覆盖 save。

### 5.3 Userspace 脚手架

- [x] 模板 `contract_example`：`schema.py`、`meta.saver`、示例 `save`（CSV）。  
- [x] `UserContractOps.validate`：schema / unique_keys / 时间字段。  
- [x] `write_user_contract_files` 允许写 `schema.py`。

### 5.4 文档

- [x] `docs/DECISIONS.md`：DEC-07。  
- [x] `docs/CONCEPTS.md` / `ARCHITECTURE.md` / `API.md` / `USER_GUIDE.md`。  
- [ ] glossary 词条（可选精修）。  
- [x] 根专题 TODO 状态。

### 5.5 测试

- [x] 基类 save / validate 测 + row_validate + 回归绿。  
- [ ] 公开 API 面是否枚举实例方法（可选；当前测 Facade）。  

---

## 6. 实施顺序（建议 PR 切片）

| 步 | 内容 | 可合并 |
|----|------|--------|
| A | infra 行校验帮手 + 单测 | 独立小 PR 或与 B 同 PR |
| B | Loader/Contract save 接口 + validate_payload + meta 规则 | Phase 1 主 PR |
| C | discovery 读 `schema.py`；userspace 模板 + validate ops | 可接在 B 后 |
| D | 文档 + DEC + version bump + API 测 | 随 B/C |
| E | 系统 key schema + 分区内 unique_keys + entity_keys 硬切 | **已完成** |

**不做（本 Phase）：** 改 DM domain、系统 kline save、sync delete API、抽独立 schema module、策略/tag 强制改写调用（仅能力就绪，调用方自愿）。

---

## 7. 风险与注意

- **强制 `unique_keys` / `base_time_field`** 可能打断现有不完整 declaration → 用渐进策略（1a/1b/1c）或 discovery 时兼容警告，避免一次红片。  
- **PER_ENTITY `unique_keys` 语义变更**（去掉 stock_id）与旧文档不一致 → DEC 写明；系统 declaration 在 E 步修正。  
- save **不**自动刷新 `contract.data`，避免与 PIT 缓存语义纠缠。  
- `meta.saver` 自由 dict：文档写清「约定由实现解释」，避免 core 解析膨胀。

---

## 8. 验收清单

- [ ] Userspace 示例：issue → fill → 修改 rows → `save` / `save_batch` upsert 成功 → 再 load 可见。  
- [ ] 系统 key：`save*` 明确失败；原有 load/`until` 行为不变。  
- [ ] validate：缺必填失败；多字段通过。  
- [ ] `./venv/bin/pytest` 相关模块通过。  
- [ ] DEC + API 已更新。

---

## 9. Phase 2 预告（本 plan 不实施）

将 DM 业务数据 load 路径迁入 contract loader（直连 Model/`infra.db`），DM 保留非业务与清算；增量 shim 迁移。详见 TODO.md「两阶段」。
