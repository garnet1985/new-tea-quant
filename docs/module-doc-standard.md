# 模块文档规范

**版本：** 1.9.0  
**最后更新：** 2026-12-21  
**适用范围：** `core/modules/*`、`core/infra/*`（及其他按 core 模块标准收口的主模块）的**文档**；`userspace/modules/*`（custom）文档文首 / `API.md` 约定相同（版本跟模块自身 semver）

> **文档 SSOT：** 模块文档的格式、清单、位置与维护规则以**本文**为准。  
> **模块规则（代码 / 测试结构 / 版本 / Facade 等）：** [`CORE_MODULE_STANDARDS.md`](../CORE_MODULE_STANDARDS.md)  
> **可 copy 骨架：** [`docs/doc_templates/module/`](doc_templates/module/)（与真实模块同结构；整棵 copy 后替换 `<xxx>`，删除不需要的可选文件）

**命名迁移：** `OVERVIEW` → `docs/CONCEPTS.md`；glossary 在模块根；临时笔记 → `docs/notes/`；用例索引 → `__test__/TEST_CASES.md`；本模块正式性能 → `__performance__/`。**v1.8.0 起**：`docs/DESIGN.md` 恢复，只写现状理由（为什么现在这样），不记被放弃的方案；`docs/DECISIONS.md` 只保留编号抉择。`docs/CONCEPTS.md` 收薄，不充当术语表。`docs/USER_GUIDE.md` 取消：用户怎么用写在知识库 wiki，白话；已有的一页不要在模块里再留一份。**v1.4.0 至 v1.7.x** 曾把设计并入决策，自本版起分开。**v1.5.0 起**：架构图 / 组件关系图以 **Mermaid** 为 SSOT；禁止用 Unicode/ASCII 方框「手绘」流程图（见 §3.1）。**v1.6.0 起**：标准 Markdown 文首统一为两行（模块·版本 + 最低兼容核心版本）；站点 `ntq_md2html` 按此解析。**v1.7.0 起**：`glossary.yaml` 以**代码中出现的英文概念解释**为主（是什么、为何存在、在代码里对应什么、关键对比）；`aliases` / `avoid` 仍保留但降为辅。**v1.9.0 起**：术语表改回解释**文档和实现里的重要概念与名词**，帮助读者看懂模块在做什么、架构怎么走。调用方式、参数、符号写在 `API.md`。各模块按此改写，未改完的文件暂时保持旧结构。

---

## 1. 放置策略与清单

> 细节文档就近放在模块内；仓库根 `docs/` 只放全局准则 / 总览 / 模板，**不**承载单模块实现细节。

| 位置 | 职责 |
|------|------|
| 模块根 `README.md` | **是什么 / 干什么**：**纯文字**介绍；**不含**代码块 |
| 模块根 `API.md` | **怎么调**：公开调用面；与 `__test__/test_api.py` 成对 |
| 模块根 `QUICKSTART.md` | **可选**；最短可运行路径 |
| 模块根 `glossary.yaml` | **概念与名词**：文档和实现里的重要概念是什么、为何存在、和相近概念差在哪；与 CONCEPTS 分离 |
| 模块根 `module_info.yaml` | 模块元数据（字段见 [CORE 指标 4](../CORE_MODULE_STANDARDS.md)） |
| 模块 `docs/ARCHITECTURE.md` | 现状：逻辑图、时序图、边界。不写历史 |
| 模块 `docs/DESIGN.md` | **可选**（架构里有一条路径需要具体理由时必写）；为什么现在这样，不列被放弃的方案 |
| 模块 `docs/DECISIONS.md` | **可选**（有过重要抉择时必写）；选了什么、为什么选它、放弃了什么 |
| 模块 `docs/CONCEPTS.md` | **可选**；只写图和术语表都装不下的机制。没有就删掉整份 |
| 模块 `docs/USER_GUIDE.md` | **不再新建**。用户怎么用写在 `modules.ntq_knowledge` 的 wiki，用白话。模块里若还留着，是没搬完的旧稿 |
| 模块根 `__performance__/` | **可选**；正式本模块性能（目录结构见 [CORE 指标 2](../CORE_MODULE_STANDARDS.md)） |
| 仓库根 `docs/` | 全局文档、模块准则、本文、可 copy 模板 |

**根目录 vs `docs/`（硬性）：** 若存在下列文件，**必须**在模块根：`README.md`、`API.md`、`QUICKSTART.md`、`glossary.yaml`、`module_info.yaml`。标准模块文档（`ARCHITECTURE` / `DESIGN` / `DECISIONS` / `CONCEPTS`）放在模块 `docs/` 根下（与 `notes/` 同级）。正式性能套件在模块根 `__performance__/`（不要放进 `docs/notes/`）。

**临时 / 开发者自用笔记：** 不设模板、不进 must 清单。草稿、边界碎记、迁移草稿、用完即删的材料等，**一律放在** `docs/notes/`（可再分子目录）。

- 不要求与 `module_info` 版本对齐，不要求交叉链接齐全。
- **不要**把正式文档（README / API / ARCHITECTURE 等）放进 `notes/`；`notes/` 内容不作为对外契约。
- 例：原 `BOUNDARY_NOTES.md`、一次性 ROADMAP 草稿 → `docs/notes/`。

### 必需文档

| 文件路径 | 受众 | 说明 | 检查方式 |
|---------|------|------|---------|
| `README.md`（根） | 使用者 | 是什么、干什么 | 文件在模块根 |
| `API.md`（根） | 调用方 | 公开接口；须有测试覆盖 | 模块根 + `__test__/test_api.py` |
| `glossary.yaml`（根） | 读模块文档的人 | 本模块概念与名词（定义要能帮人读懂 README、架构和实现说明） | 文件在模块根；见 §3 glossary |
| `module_info.yaml`（根） | 维护者 | 元数据 | 见 CORE 指标 4 |
| `docs/ARCHITECTURE.md` | 维护者 | 结构图、架构图、数据流（若有）；有版本 | 在 `docs/` |
| 知识库 wiki | 用户和助手 | 怎么用、怎么配、常见坑；白话 | `modules.ntq_knowledge` 的 wiki。已有一页就不要在模块里再写一份 |

### 可选文档

| 文件路径 | 受众 | 说明 | 何时需要 |
|---------|------|------|---------|
| `QUICKSTART.md`（根） | 要马上跑起来的人 | 最短可运行路径 | API 单条举例不够时 |
| `docs/DESIGN.md` | 维护者 | 现状理由：这条路径为什么现在这样 | 架构里有一条路径需要具体理由时 |
| `docs/CONCEPTS.md` | 要懂机制的人 | 图和术语表都装不下的机制；保持薄 | 确有这种机制时；否则删除 |
| `docs/DECISIONS.md` | 维护者 + 未来维护者 | 重要抉择（每条独立编号） | 有过取舍时 |

### 受众分工

| 目标 | 文档 |
|------|------|
| 是什么、干什么 | `README.md` |
| 文档和实现里的概念、名词（是什么 / 为何有 / 和相近词差在哪） | `glossary.yaml`（与 CONCEPTS **分开**） |
| 图装不下的机制 | `docs/CONCEPTS.md`（可选；没有就不要写） |
| 快速上手 | `QUICKSTART.md`（可选）+ `API.md` |
| 正确调用 | `API.md` |
| 怎么用、怎么配 | 知识库 wiki（白话）。不写模块 `USER_GUIDE.md` |
| 现在长什么样、怎么走 | `docs/ARCHITECTURE.md` |
| 为什么现在这样 | `docs/DESIGN.md`（可选；要写理由时必写） |
| 哪次重要抉择、放弃了什么 | `docs/DECISIONS.md`（可选；有取舍时必写） |

### 模板用法

新建或整改模块时，整棵 copy [`doc_templates/module/`](doc_templates/module/) 到目标模块根，将 `<xxx>` 占位符替换为模块内容；不需要的可选文件（`QUICKSTART` / `docs/DESIGN` / `docs/DECISIONS` / `docs/CONCEPTS` / `__performance__/`）整份删除。固定章节以骨架内文件为准。

### 命名与位置

- 根目录文件名固定；`docs/` 下 `ARCHITECTURE.md` / `DESIGN.md` / `DECISIONS.md` / `CONCEPTS.md` / `USER_GUIDE.md` 使用大写（不要小写变体）。
- ❌ 不并行维护 `api.yaml` / `docs/API.md` 与根目录 `API.md` 多套 API 真源。
- ❌ 不把唯一人读 API 文档只放在 `docs/` 而模块根缺失 `API.md`。

### 架构 / 设计 / 决策 / 概念

| | ARCHITECTURE | DESIGN（可选） | DECISIONS（可选） | CONCEPTS（可选） |
|--|--------------|----------------|-------------------|------------------|
| 核心回答 | 现在有什么、怎么走 | 为什么现在这样 | 哪次重要抉择 | 图和词条都装不下的机制 |
| 内容 | 逻辑图、时序图、状态图、边界 | 现状理由，对应架构里的路径 | 编号条目：是什么 / 为什么选它 / 放弃了什么 | 短文；没有这种机制就不要这个文件 |
| 有无历史 | 无 | 无（不写被放弃的方案） | 有，追加、不改旧条 | 无 |
| 不写什么 | 选型过程、废弃方案 | 目录树、大图、候选清单 | 把架构图再贴一遍 | 术语表、分支总表 |

设计里需要点出某次取舍时，链到 `DECISIONS.md` 的编号，不把放弃清单抄进来。

### glossary vs CONCEPTS

| | `glossary.yaml` | `docs/CONCEPTS.md` |
|--|-----------------|-------------------|
| 写什么 | **单个概念或名词**：是什么、为何存在、与相近概念差在哪 | 架构图表达不完、又不是一个词的机制 |
| 形态 | 按词条；`definition` 用可读短段（可多句），不是一句话标签 | 短文。能收成图的，图放架构，这里不留平行长文 |
| 不写什么 | 完整调用教程、目录树、历史选型 | 把每个词再抄一遍定义；把导航分支写成总表 |

二者**不合并**。概念文档不是术语表的加长版。范例：[`core/modules/backtest_engine/glossary.yaml`](../core/modules/backtest_engine/glossary.yaml)。

### 交叉链接（最低要求）

- `README.md` 链到 `API.md`、`glossary.yaml`、`docs/ARCHITECTURE.md`；若有则链 QUICKSTART / docs/DESIGN / docs/DECISIONS / docs/CONCEPTS。不链 `USER_GUIDE.md`
- `docs/ARCHITECTURE.md` 链到 `../API.md`、`../glossary.yaml`；若有 DESIGN / DECISIONS / CONCEPTS 则链
- `docs/DESIGN.md` 按路径引用架构里的图，不把图再画一遍；取舍只链决策编号
- `docs/DECISIONS.md` 引用 `ARCHITECTURE.md` 的现状，不重复粘贴结构说明

### 版本一致性

`module_info.yaml` 是模块版本 SSOT。下列位置的版本字段必须与它一致（`devcli.py p` / pack 会检查；非 `--check-only` 时还会按 SSOT 改写文首数字与历史别名）。

**字段名（硬性，禁止别名）：**

| 位置 | 字段 | 例 |
|------|------|----|
| `module_info.yaml` | `version`；（若有活跃条目）changelog 条目 version | `0.4.0`；无改动可为 `changelog: []` |
| `module_info.yaml` | `min_compatible_core`（原 `compatible_core_versions`） | `0.4.5`（单一版本号，无 `>=`） |
| `module_info.yaml` | `package` / `group` / `license` | 见 CORE 指标 4 |
| `module_info.yaml` | `name` | `modules.strategy` / `modules.cli` / `ui` / `bff` / `tables` |
| `module_info.yaml`（可选） | `display_title` | 站点/文档展示标题；见 CORE 指标 4 |
| Markdown 文首第 1 行 | `**模块：**` · `**版本：**` | `**模块：** `modules.cli` · **版本：** `0.4.5`` |
| Markdown 文首第 2 行 | `**最低兼容核心版本：**` | `**最低兼容核心版本：** `0.5.0`` |
| `glossary.yaml` 头注释 | `# Version:` / `# Compatible-Core:` | `# Version: 0.4.0` / `# Compatible-Core: 0.5.0` |

禁止用 `**覆盖版本：**`、`**当前基线版本：**`、`**最低核心版本：**` 表示模块 / 核心兼容版本。

**统一 Markdown 文首（紧跟 `#` 标题之后；两行之间空一行）：**

```markdown
**模块：** `<module_info.name>` · **版本：** `<module_info.version>`

**最低兼容核心版本：** `<module_info.min_compatible_core>`
```

**须带标准文首的文件（存在则检查；范围与 `devcli.py p` 一致）：** `API.md`、`glossary.yaml`、`QUICKSTART.md`、`docs/ARCHITECTURE.md`、`docs/DESIGN.md`、`docs/CONCEPTS.md`、`__performance__/README.md`、`__performance__/CASES.md`、模块内全部 `**/TEST_CASES.md`。`README.md` 与 `docs/` 根下其它 md（如 `USER_GUIDE` / `DECISIONS`）若文首已写版本字段，也必须是完整两行头且等于 SSOT。`docs/notes/` 不检查。

版本 bump 语义见 [CORE 指标 11](../CORE_MODULE_STANDARDS.md)。

---

## 2. 模块根 `API.md` 内容

> **位置（硬性）：** `API.md` 必须放在**模块根目录**（与 `README.md`、`module_info.yaml`、`<module>.py` 同级），**不得**只放在 `docs/API.md`。  
> **测试（硬性）：** 与 `__test__/test_api.py` 成对；`API.md` 声明的公开 API **必须有测试覆盖**（测试目录见 [CORE 指标 2](../CORE_MODULE_STANDARDS.md)）。  
> 人读 API 只维护这一份；不要求、不并行维护根目录 `api.yaml`。  
> 版式以 [`doc_templates/module/API.md`](doc_templates/module/API.md) 为准。

**文首：**

- 统一两行头：`**模块：**` · `**版本：**` + `**最低兼容核心版本：**`（见 §1 版本一致性）
- 说明：本文件是公开调用面的唯一人读文档；所列入口须有 `__test__/test_api.py` 覆盖

**层级（固定）：**

```text
## <ClassName>                 # Facade / 公开类 / 契约类型
### <namespace>                # 可选；无 namespace 则省略
#### <method_name>             # 无 namespace 时方法用 ###
```

**每个方法固定块：**

1. 标题：`#### <method_name>`（或无 namespace 时的 `### <method_name>`）
2. 下一行：反引号完整签名（含默认值与返回注解，与代码一致）
3. 列表字段（键名固定）：
   - **类型：** `instance` / `classmethod` / `static`
   - **状态：** `experimental` / `beta` / `stable` / `deprecated`（取值约束见下「稳定性」）
   - **引入版本：** 该入口引入时的模块版本
   - **描述：** 一句话职责
   - **参数：** 无参写 `无`；有参用三列表格；可选参数名字列标 `(可选)`
   - **返回值：** 单值一行 `类型 — 语义`；多字段再用表格
4. 可选：**错误与异常：**、**举例：**

类或命名空间下若单独写 **状态：** 与 **描述：**，两行之间必须空一行，或改成与方法相同的列表。不要靠行尾空格把它们粘成一段。

**稳定性（硬性）：**

| 项目 / core 版本 | 公开 API「状态」允许值 |
|------------------|------------------------|
| core 仍为 `0.x`（未到 **1.0.0**） | 最高 **`beta`**：只许 `experimental` / `beta` / `deprecated`；**禁止**标 `stable` |
| core ≥ **1.0.0** | 可用满档：`experimental` / `beta` / `stable` / `deprecated` |

> 当前仓库 core 为 `0.x`（见 `core/system.json`）。整改与新建模块的 `API.md` 一律按上表：成熟公开入口写 `beta`，不要写 `stable`。

**禁止项：**

- ❌ 不写内部私有方法（不出现 `internal`）
- ❌ 不与 `CONCEPTS.md` / `ARCHITECTURE.md` 大段重复
- ❌ 不并行维护第二份 API 真源（`api.yaml`、`docs/API.md` 等）
- ❌ 不在无 `__test__/test_api.py` 覆盖的情况下把入口标成对外可用（`beta` / 日后 `stable`）
- ❌ core 未到 1.0 时把任何公开入口标成 `stable`

**遗留：** 历史上部分模块使用根目录 `api.yaml` 或 `docs/API.md`。自 **1.2.0** 起统一为模块根 `API.md`；存量迁移完成后删除，标准不再要求。

---

## 3. 各文档内容结构

> 细节与 `<placeholder>` 以 [`doc_templates/module/`](doc_templates/module/) 为准。

| 文档 | 必需内容 | 检查方式 |
|------|---------|---------|
| `README.md` | 见下「README 结构」；偏使用者 | 含必须章节；版式见模板 |
| `glossary.yaml`（根） | 见下「glossary 结构」 | terms 含可读 `definition`；词条名用中文概念名 |
| `QUICKSTART.md`（根，可选） | 见下「QUICKSTART 结构」 | 有则含最小示例 |
| `docs/CONCEPTS.md`（可选） | 见下「CONCEPTS 结构」；只写图和词条装不下的机制 | 有则文首有版本；非词条表；没有就不要这个文件 |
| `docs/ARCHITECTURE.md` | 见下「ARCHITECTURE 结构」 | 文首有版本；现状逻辑图 |
| `docs/DESIGN.md`（可选） | 见下「DESIGN 结构」；现状理由 | 有则有版本 |
| `docs/DECISIONS.md`（可选） | 见下「DECISIONS 结构」；编号抉择 | 有则有版本 |
| `docs/USER_GUIDE.md` | 不再作为标准文档。用户用法搬进知识库后删除 | 新模块不要建这个文件 |
| `API.md`（模块根） | 见上文 §2；且有 `__test__/test_api.py` 覆盖 | 签名与代码一致；测试存在 |

### `README.md`（纯文字；模板见 [`README.md`](doc_templates/module/README.md)）

| 章节 | 必须 / 可选 | 说明 |
|------|------------|------|
| 标题 + 一句话职责 | 必须 | `# <Display>（\`<namespace.module>\`）` + 一行做什么 |
| 适用场景 | 必须 | 2～4 条文字 |
| 模块依赖 | 必须 | 对齐 `module_info.yaml`；无则写「无」；不贴代码 |
| 设计初衷 | 可选 | 解决什么问题 / 不做什么；短；不写未来规划 |
| 常见问题 | 可选 | 短文字 Q&A；名词 → glossary；原理 → docs/CONCEPTS；调用 → API |
| 相关文档 | 必须 | 链到 `API.md`、`glossary.yaml`、`docs/ARCHITECTURE.md`；若有则链其余 |

### `docs/CONCEPTS.md`（可选；模板见 [`docs/CONCEPTS.md`](doc_templates/module/docs/CONCEPTS.md)）

> 只写架构图装不下、又不是单个词条的机制。词进 `glossary.yaml`，路径进架构图。  
> 写出来仍是术语表或分支总表时，**删掉本文件**，不要留一份厚文。

| 章节 | 必须 / 可选 | 说明 |
|------|------------|------|
| 文首（模块名 + 版本 + 本文补充哪一个机制） | 有则必须 | 版本 = `module_info.yaml` |
| 机制 | 有则必须 | 短。能画成图的不要在这里再写一遍 |
| 相关文档 | 有则必须 | ARCHITECTURE、glossary.yaml |

### `glossary.yaml`（模板见 [`glossary.yaml`](doc_templates/module/glossary.yaml)）

> **目的（v1.9）：** 解释本模块**文档和实现里的重要概念与名词**，让读者看懂 README、架构、设计和实现说明。术语表回答「这个词是什么意思」，不回答「这个函数怎么调」。  
> **收录标准：** README、架构、设计、概念说明或实现叙述里真实出现，且读者会问「这是什么 / 和那个有什么区别」的概念。调用签名、参数、字段、内部函数名放在 `API.md`。跨模块通用词若本模块文档离不开，用本模块的意思写一条。  
> **写法：** 词条名用中文。文档里必须保留的原名或英文，写成 `also`，站点显示为「中文（原名）」。`definition` 用白话短段回答是什么、为何存在、和相近概念差在哪；先用日常说法，金融或计算机里不好懂的词第一次出现时用一句人话说明。必须出现的原名写成「中文（原名）」。  
> **不写：** 调用示例、导入路径、参数表、为了解释某一个符号而单独立条。  
> **不与** `docs/CONCEPTS.md` 合并。一步装不下的机制仍写概念说明。  
> **改写节奏：** 各模块按此改写。尚未改写的文件可以暂时保留旧字段（`in_code` / `aliases` / `avoid`），站点继续按旧结构显示。

| 字段 | 必须 / 建议 | 说明 |
|------|-------------|------|
| `terms.<中文名>` | 必须 | 词条名，读者在文档里看到的概念 |
| `terms.<中文名>.definition` | 必须 | 白话短段（可多句 YAML `|`）；写清本模块含义与关键对比，难词先用人话说明 |
| `terms.<中文名>.also` | 建议 | 文档或实现里的原名；有则站点显示「中文（原名）」 |
| `terms.<中文名>.id` | 必须 | 页内锚点，小写英文与连字符，如 `formal-slice` |

### `QUICKSTART.md`（可选；模板见 [`QUICKSTART.md`](doc_templates/module/QUICKSTART.md)）

> 只写**一条**最短主路径。API 单条举例已够用时可**省略**。

| 章节 | 必须 / 可选 | 说明 |
|------|------------|------|
| 文首（模块名 + 版本 + 覆盖哪条路径） | 有则必须 | 版本 = `module_info.yaml` |
| 前置条件 | 有则必须 | 可写「无特殊前置」 |
| 最小示例 + 预期结果 | 有则必须 | 可运行代码；与实现一致 |
| 下一步 | 有则必须 | 链到 API、glossary；（若有）docs/CONCEPTS；README；pytest |

### `docs/ARCHITECTURE.md`（模板见 [`docs/ARCHITECTURE.md`](doc_templates/module/docs/ARCHITECTURE.md)）

> **只写现状。** 不写方案对比（→ DECISIONS），不写理由长文（→ DESIGN）。**必须有版本。**  
> 有分支、确认、多出口的主路径，要有时序图或状态图，不能只留一张箱子图。图示写法见下 **§3.1**。

| 章节 | 必须 / 可选 | 说明 |
|------|------------|------|
| 文首版本 + 定位 | 必须 | 版本 = `module_info.yaml` |
| 职责与边界（负责 / 不负责） | 必须 | 已定结论；勿用 In/Out of scope 作标题 |
| 模块结构图 | 必须 | 目录 / 包结构（` ```text ` 树即可） |
| 架构图 | 必须 | 组件 / 分层 / 主调用关系（**必须** ` ```mermaid `） |
| 主路径 | 有分支时必须 | 每条主要路径一张时序图或状态图；只画现在的走向 |
| 数据流 | 可选 | 有显著数据流时写 |
| 依赖 | 建议 | 对齐 `module_info.yaml` |
| 相关文档 | 必须 | API、glossary；（若有）DESIGN / DECISIONS / CONCEPTS |

### 3.1 图示约定（Mermaid SSOT）

> 目标：仓库内架构图可在 GitHub / IDE / 官网文档管道中稳定渲染；**不再**依赖自研 ASCII 方框解析。

| 用途 | 写法 | 说明 |
|------|------|------|
| **架构图 / 组件关系 / 分层调用** | **` ```mermaid `** | **SSOT**。优先 `flowchart TB` 或 `flowchart LR`；节点用短 id + 方括号标签 |
| **目录 / 包结构树** | **` ```text `** | `├──` / `└──` 树；**不要**用 Mermaid |
| **短线性步骤**（≤ ~8 步、无分支） | **` ```text `** | 可用 `→` 链式；也可改成 Mermaid |
| **有分支 / 并行 / 多出口的数据流** | **` ```mermaid `** | 与架构图同一语法 |

**允许的 Mermaid 子集（正式文档）：**

- 推荐：`flowchart TB` / `flowchart LR`（含 `-->`、`---`、`\|label\|`、`{}` 判断节点）
- 可用：`sequenceDiagram`（主路径的时序）、`stateDiagram-v2`（状态是主叙事时）
- **不要**在正式 ARCHITECTURE 里用：`gantt`、`pie`、`gitGraph`、复杂 `classDiagram`（易碎、难审）

**源码可读性（硬性习惯）：**

- 节点标签**短**（一个名字 / 一层包名即可）；**禁止**在标签里堆职责列表或写 `<br/>`
- 图只表达**谁连谁**；职责、文件、方法名放在目录树或图下一二句说明
- 对照好例子：[`tag/docs/ARCHITECTURE.md`](../core/modules/tag/docs/ARCHITECTURE.md) 的架构图——裸源码也能扫出调用关系
- 若一张图在**未渲染**时都扫不动，说明写复杂了，应拆图或改回短标签，而不是把 ASCII 方框原文塞进 Mermaid

**禁止：**

- ❌ 用 `┌─┐` / `└─┘` / `│` 画的 **Unicode 方框图** 表达架构或调用关系（存量迁到 Mermaid）
- ❌ 用 `+---+` 一类 ASCII 边框图表达同上
- ❌ 同一关系既维护一份 ASCII 方框又维护一份 Mermaid（只留 Mermaid）

**官网 / md2html：** Mermaid 围栏原样进入富文本（如 `<pre class="mermaid">`），由前台渲染；目录树与短 `text` 步骤按普通 `<pre>` 输出，不做方框解析。

**存量：** 发现方框图即改为 Mermaid；仅目录树与短步骤的 `text` 可保留。

### `docs/DESIGN.md`（可选；模板见 [`docs/DESIGN.md`](doc_templates/module/docs/DESIGN.md)）

> 现状理由。架构回答「有什么、怎么走」，本文回答「为什么现在这样」。有一条主路径需要具体理由时必写；理由只是决策条目的复述时**省略整文件**，在架构里链到决策编号。

| 章节 | 必须 / 可选 | 说明 |
|------|------------|------|
| 文首（模块名 + 版本） | 必须 | 版本 = `module_info.yaml`；链到 ARCHITECTURE |
| 按路径写理由 | 必须 | 每节对应架构里的一条路径；写约束和具体原因 |
| 相关文档 | 必须 | ARCHITECTURE；有取舍则链 DECISIONS 编号 |

不写候选方案清单，不写「放弃了什么」。那是决策。

### `docs/DECISIONS.md`（可选；模板见 [`docs/DECISIONS.md`](doc_templates/module/docs/DECISIONS.md)）

> 重要抉择。有过取舍时必写；没有就**省略整文件**。现状理由在 DESIGN，不在这里展开成设计说明。

| 章节 | 必须 / 可选 | 说明 |
|------|------------|------|
| 文首（模块名 + 版本 + 一句话说明） | 必须 | 版本 = `module_info.yaml` |
| 决策点（`## DEC-01:`、`## DEC-02:`…） | 必须 | 每条独立编号，追加在末尾不回头改历史 |

| 每个决策点的固定结构 | 必须 |
|-------------------|------|
| 编号 + 标题 | 如 `## DEC-01: 数据库引擎选择` |
| 是什么 | 一句话决定（选 DuckDB 作为默认引擎） |
| 为什么选它 | 核心理由（多进程 worker 池支持好、列式存储、开箱即用） |
| 放弃了什么 | 列方案 B / C 及放弃理由（Postgres：安装重；MySQL：列式支持差） |
| 影响（可选） | 这个决定带来的约束或后续事项 |

### 用户用法（知识库）

用户会问的「怎么配、怎么用、踩了什么坑」写在 `modules.ntq_knowledge` 的 wiki，**用白话**：少用模块内部称呼，第一次出现的英文词用中文说清。知识库里已经有同一件事，就改那一页，不要在模块里再留 `USER_GUIDE.md`。

开发者才需要的工具（没有用户会来问）不进知识库，也没有用户指南。看 README 和 API。

### 写作约束

- 中文为主，英文术语可括注；短句，避免营销腔
- **缩写与生僻英文须可读：** 如 `NTQ`（New Tea Quant）、`Facade`（门面：对外统一入口）等，读者未必熟悉。做法二选一或并用：  
  1）**首次出现**用中文释义或括注全称；  
  2）收入本模块 [`glossary.yaml`](doc_templates/module/glossary.yaml)，正文可写「见术语表」。  
  不要在 README 首句堆未解释的英文黑话。
- **README 尽量不出现代码块**；上手代码放 `QUICKSTART`（若有）或 `API.md` 举例；原理放 `CONCEPTS`（若有）
- 非 `API.md` / `docs/DECISIONS.md` 不写历史沿革，只描述当前事实（DECISIONS 每条独立、追加式，天然可追溯）。`docs/DESIGN.md` 只写现状理由，不写被放弃的方案
- 避免多文档大段重复：重复处用相对链接
- `QUICKSTART` / `API.md`（及 CONCEPTS 内示意代码）须可运行或明确标注占位
- 所有相对链接须在仓库内可打开
- README **不写**路线图 / 大段原理 / 上手教程（分属路线图文、CONCEPTS、QUICKSTART）

### 维护触发（满足任一即同步文档）

- 公共 API 变更（新增、删除、参数变化）
- 模块职责边界变化
- 关键流程变化（执行链路、数据流、存储结构）
- 配置结构变化（字段、默认值、语义）

---

## 4. `TEST_CASES.md` 与性能文档

### `__test__/TEST_CASES.md`

> 模块根 `__test__` 必须维护一份；功能包级可选；**取代** `test_cases.yaml`。  
> 模板：[`__test__/TEST_CASES.md`](doc_templates/module/__test__/TEST_CASES.md)。  
> 测试类型与目录职责见 [CORE 指标 2](../CORE_MODULE_STANDARDS.md)。

**固定结构：** 文首（模块 / **版本：** / 路径）→ Scope → 负责 / 不负责 → 若干 `## Scenario` → 其下 Case 表（函数名 / 文件 / 说明）。

**规则：**

- Case 名与 pytest 函数名一致，且能在表中落到具体 `test_*.py`。
- 模块根 API suite：Scenario/Case 映射 `API.md` 公开面。
- 包内 suite：仅 unit；不测他包/他模块职责。
- 不测本模块职责外的 infra 行为（应在对应 infra 模块的 suite 中测）。

### `__performance__/` 文档（可选）

> 目录与运行约定见 [CORE 指标 2](../CORE_MODULE_STANDARDS.md)。  
> 模板：[`__performance__/README.md`](doc_templates/module/__performance__/README.md)、[`CASES.md`](doc_templates/module/__performance__/CASES.md)。

| 文件 | 内容 |
|------|------|
| `README.md` | 如何运行、环境/机器假设、指标含义 |
| `CASES.md` | 性能场景与 case；对应 `scripts/` |

---

## 5. 文档检查清单（摘要）

| 检查项 | 说明 |
|--------|------|
| 文档齐全 | 根：README + API + glossary + module_info；docs：ARCHITECTURE；（可选）QUICKSTART / DESIGN / DECISIONS / CONCEPTS。用户用法在知识库，不要求 USER_GUIDE |
| 从模板 copy | 章节与 [`doc_templates/module/`](doc_templates/module/) 一致 |
| 版本号一致 | module_info 与各文档文首 `**版本：**` / `# Version:` 一致；`devcli.py p` 闸门 |
| 文档同步 | 与代码一致；触发见 §3 |
| 根目录 `API.md` | 签名 / 状态 / 参数表对齐代码；有 `test_api.py` |
| 无双源 | 无并行 `api.yaml` / `docs/API.md` |
| `TEST_CASES.md` | scenario/case 与 pytest 对齐；无遗留 `test_cases.yaml` |
| DESIGN / DECISIONS | 有理由则有 DESIGN（只写现状为什么）；有取舍则有 DECISIONS（编号抉择，含放弃了什么）。二者不把同一段话各写一遍 |
| 图示 | ARCHITECTURE「架构图」为 Mermaid；无 Unicode/ASCII 方框流程图；目录树用 `text`（§3.1） |

模块创建 / 维护 / 清理的完整清单（含代码与测试）见 [`CORE_MODULE_STANDARDS.md`](../CORE_MODULE_STANDARDS.md)。

---

**参考：**

- [`CORE_MODULE_STANDARDS.md`](../CORE_MODULE_STANDARDS.md) — 模块创建与维护准则
- [`doc_templates/module/`](doc_templates/module/) — 可 copy 骨架
- [`docs/README.md`](README.md) — 仓库文档导航
- 术语表示例（概念与名词）：[`core/modules/backtest_engine/glossary.yaml`](../core/modules/backtest_engine/glossary.yaml)
