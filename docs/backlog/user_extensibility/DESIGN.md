# 模块可扩展性 — 设计备忘（实施前）

**状态：** 讨论中 — **先澄清，再写代码**。  
**边界：** [BOUNDARY.md](./BOUNDARY.md)（产品红线仍有效；词汇以本文「已拍板」为准若有冲突）。  
**待办索引：** [TODO.md](./TODO.md)  
**Custom 内容布局：** [CUSTOM_MODULE_CONTENT.md](./CUSTOM_MODULE_CONTENT.md)（extensions → custom 模块；strategy/tag 仍是运算资产）  
**目标：** 0.8.x 机制；本文件不代替各模块 `docs/DECISIONS.md`（拍板后回写标准与模块决策）。

---

## 实施主线（四大块，未开工）

1. **基础模块：** Module Manager（发现 + custom 状态）；Locale（先语言 + fallback；格式后置）
2. **存量对齐：** `module_info` 新语义；每模块 `locale/<lang>/`；用户可见文案 → key
3. **每模块 conf/prefs：** 模块根目录默认 + userspace override；可挂 UI（**专题再聊**）
4. **BFF/UI 协议：** 固定路由 + 槽位/action DTO，支撑 hooks 与 conf

建议顺序：本文澄清完毕 → 主线 1 → 2/3 分批 → 4。  
`modules.ntq_external` 为 `package: custom`（`group: official`），物理路径 `userspace/modules/`（**不入 git 跟踪**，随 `userspace.zip` / `devcli pu` 安装）；默认启用，可在设置「模块」关闭；调用方经 `gate.is_enabled` 软降级。

---

## 已拍板

### 产品红线（继承 BOUNDARY）

- 不做 Drupal/CMS：不关核心能力当「模块开关」。
- 不做任意 Flask blueprint / 任意前端组件 / 全局 `hook_alter`。
- 不做运行时热改 Python import 图；装配在启动或任务前。
- UI 只进 **固定槽位**；贡献为 **DTO**，官方渲染器绘制。
- 坏扩展失败隔离，不拖垮 core。

### 开关：只由 `package` 决定（无第二维）

| `package` | 含义 | 用户可否 disable / 改模块状态 |
|-----------|------|-------------------------------|
| `core` | 产品核心业务模块 | **否**（无权限改状态） |
| `system` | 系统骨架（infra / bff / ui / tables 等） | **否** |
| `custom` | 用户自定义模块 | **是** |

- **不**另设 `optional` / `switchable`：关与不关 **只看 package**。日后官方可关能力（如 ntq）须变成 `package: custom`（或等价用户/可选包语义），不能一边标 core 一边可关。
- 核心模块配置：**不能**靠「关模块」；只能通过 **userspace override** 改允许覆盖的 conf。
- **`core` vs `system`：** 仅 **归属标签**（清单/文档分类）；开关规则相同（都不可改状态）。

### `module_info.package`（重定义）

- **不再**表示 Python 包路径；import 由目录约定推导。
- 取值只有两个：正式 `core/**` → `core`；`userspace/modules/*` → `custom`（含官方 `ntq_external`）。UI 分区用 `group`（约定 `core` / `system` 等）。
- **v1：** 1 目录 = 1 `module_info` = **1 开关单元**。

### 统一模块清单（typed 也算）

- **所有模块**进 Module Manager 统一管理（含现有 typed：strategy / tag / post_process / … 及 core/custom 包）。
- **能否改 enabled：** 只看 `package`（仅 `custom` 可改）；`core` 在清单里只读。
- typed 原有 `is_enabled`：**收敛为 Manager 的 enabled 语义**（写路径经 Manager；适配器读写原存储，对外 SSOT 是 Manager）。
- **已落地：** `typed.post_process.<key>` / `typed.strategy.<key>` / `typed.tag.<key>`（适配器读写原 JSON / `settings.py`）。

### 版本字段

| 字段 | core | custom |
|------|------|--------|
| `version` | = 当前仓库 core 版本 | 模块自身版本 |
| `min_compatible_core` | = 当前仓库 core 版本 | **最低兼容** core 版本 |

- 字段名定为 **`min_compatible_core`**（原 `compatible_core_versions` 废弃）。
- **禁止** `>` / `>=` / range 符号；值为单一版本号字符串（如 `"0.6.0"`）。
- **`module_info` = 模块元数据 SSOT**：凡标准规定写在 info 里的字段，以该文件为准（不再另设根级 `VERSION` 文件当第二真相）。
- **当前 core 版本：** 取各 `package: core` 模块 info 中的 `version`（及同值的 `min_compatible_core`）；`devcli p` **校验它们必须彼此一致**，该一致值即发行 core 版本。
- **changelog：** 本版有改动才写；无改动不写；允许 `changelog: []`。**中文一句话简述**，不写细节。
- **历史：** 活跃 `changelog` 只留当前相关；旧记录归档二选一——推荐 **`docs/changelog_history.md`（或 `.yaml`）**；或 info 内只读 `history`。归档不参与校验/运行时。
- **文档文首（package: core）：** 强制与 info 中 `version`（= core 版本）一致。

### Dependencies

- **禁止** `core` → `custom`。
- **允许** `custom` → `custom`；装配前做 **拓扑排序**。
- **Enable：** 依赖未满足（缺失 / disabled / 不健康 / **版本不满足**）→ **无法 enable**。
- **Disable：** 若有下游依赖本模块 → **警告**「关闭将导致下游不可用」，用户确认后 **连带关闭下游**（按拓扑逆序）。
- 扩展方向：custom 经 hooks + Facade 挂 core；core 不得依赖 custom 才能启动。
- system↔core 依赖方向：保持今日实际图，写入标准时再抄清（E3 可随标准文档补，不挡 Manager）。

**要不要写依赖版本号：**

| 依赖边 | 是否标注版本 | 理由 |
|--------|--------------|------|
| → `core` / `system` | **否**（只写 `name`） | 同发行钉死同一 `version`；兼容性用本模块自己的 **`min_compatible_core`** 表达即可，避免每个 dep 重复钉同一号 |
| `custom` → `custom` | **是**（必填 `min_version`） | 目标模块自管 semver，会漂；enable 时校验已装版本 ≥ `min_version`（单一版本号，无 `>=` 符号写在字符串里——字段名已表达「最低」） |

条目形态（标准 / 模板）：

```yaml
dependencies:
  - infra.discovery          # 指向 core：仅 name
  - name: my_other_custom    # 指向 custom：必须带 min_version
    min_version: "1.2.0"
```

### 其它 info 字段

| 字段 | 约定 |
|------|------|
| `name` / `description` / `dependencies` | 保留 |
| `group` | 每模块只能一个；**自由标签**（约定 `core` / `system` / `official` 等）；UI 同名归同一 section |
| `hooks` | 可选；有则表示可挂扩展点 |
| `display_title` | **可选**；站点/文档展示标题（非运行时） |
| Facade | 不进 info；同名入口 + contracts |
| Locale / conf / const / **LICENSE 文件** | 不进 info；见目录约定 |

### LICENSE 文件（模块根，不是 info 字段）

- 每个模块根放 **`LICENSE`**（或 `LICENSE.txt`），**不**把 license 写进 `module_info`。
- **标准开源许可：** 文件内写许可短名 + 公网全文 URL（不必粘贴全文）。
- **自拟许可：** 文件内写清全文（或模块专属条款）。
- **与仓库根相同的 NTQ 许可：** 文件内标明指向仓库根 [`LICENSE`](../../../LICENSE) 即可（例：`See repository root LICENSE` / 相对路径说明），不必复制全文。

### 模块根目录：`conf/` 与 `const/`

| 目录 | 内容 |
|------|------|
| `conf/` | 模块**可配置**默认值（`defaults.yaml`；可被 userspace override）；面向用户/运维可调参数 |
| `constants/` | 模块**内部**常量（固定值，非 prefs） |
| `const.py` | 模块根；**对外**常量 / 枚举（跨模块只经此处）。勿建 `const/` 包（会盖住 `const.py`） |
| `locale/` | 文案包（见上） |

`conf/` / `constants/` / `const.py` / `locale/` 并列在模块根；分批收散落字面量。仅模块内用 → `constants/`；跨模块 → 根 `const.py`。

### Locale（全局模块 + 每模块 `locale/`）

**全局 Locale 模块 — 放置：`core/infra/locale`（`package: core`，`group: system`）**

- 跨切能力（和 discovery / project_context 同类），不是业务域模块；故放 **infra**，不放 `modules.locale`。
- 维护 **全局状态**：用户当前语言；**持久化在 userspace prefs**（具体键路径实现时定，经 Locale Facade 读写，业务不直接碰文件）。
- 显示时：业务只拿 **key**，经 Locale 按「当前语言 → fallback」解析。
- 对外 **`t(key, …)`**：可翻译的用户可见输出必须用 `t` 包裹（调试日志除外）。
- 与 `Utils.locale.is_china`（地理）**拆名**，互不替代。

**每模块目录约定**

```text
<module_root>/locale/
  en/                 # 必选：英语 = 唯一默认 fallback
    messages.json     # 可多个文件；仅扁平 JSON
    errors.json
  zh_hans/            # 简体（BCP 47 script：Han Simplified）；产品官方维护
    messages.json
  zh_hant/            # 繁体命名仍合法；**产品当前不维护、不进切换器**
    messages.json
  de/
    ...
```

- **产品出站语言：** 当前仅 **`zh_hans` + `en`**（`PRIMARY_LANGS` / 切换器：**中文在上**）；其它语言目录可存在，但不自动进 UI。
- 语言目录名 = lang key；**一律小写 + underscore**：中文为 **`zh_hans`** / **`zh_hant`**（不用 `zh-Hans` 大小写混写，避免 prefs / API / `loc()` kwargs 写错）。
- **中文怎么区分：** 用 **文字（script）** 区分简繁，不是国家/地区——`hans` = 简体字形，`hant` = 繁体字形。与 `zh-CN` / `zh-TW`（地区）不同，**不绑定政治实体**。旧值 `zh-Hans` / `zh-Hant` 读入时归一成 `zh_hans` / `zh_hant`。
- **禁止**中文包使用地区码目录：`zh-CN` / `zh-TW` / `zh-HK` 等。
- **不用**自造 `zh-fan` / `simplified` 目录名；正式 key 就是 `zh_hans` / `zh_hant`。
- 不设笼统 `zh/` 正式包。其它语言用常规码（`en`、`de`、`ja`…）。
- **每个模块都必须有 `en/`**；缺英包 = 校验失败。
- **不强制** key 带模块前缀；撞键后加载覆盖并告警。

**文件格式**

- 语言包 = **扁平 JSON**：`{ "save_ok": "Saved" }`，**禁止嵌套对象**。
- v1 只认 `.json`；同一 `lang` 下多个文件合并进该语言字典。

**解析顺序**

1. userspace prefs 里的当前语言（值如 `en` / `zh_hans`；用户 `set_lang` 后才有）  
2. 无 prefs → 中文系统 → `zh_hans`；否则 conf `default_lang` / 产品默认 **`zh_hans`**（英文 OS 不自动切 `en`）  
3. 产品 `Locale.t` / FED 文案包：**只查当前语言**；缺 key → 可见占位 **`⟪key⟫`**（不静默回落其它语言）。`loc()` 内容字段仍可 `default=zh_hans`。  

**FED / BFF：** 短文案同一 key 空间；**BFF（及后端）先 `t()`**，FED 首期吃已译文案，不跑第二套 i18n。agent wiki 等长文 **首期不进** locale 迁移。

**Userspace 配置内联多语：** `from core.infra.locale import loc`（`loc(zh_hans=…, en=…, default=…)`）。与产品 `Locale.t(key)` 分工明确——`t` 查模块 message 表，`loc` 把各语言正文写在 settings 字段上。策略 / 标签 / data_contract 等共用这一入口，**不**挂在各业务模块 Facade 上。

### Conf + userspace override（已拍板）

**模式：** core / system / custom **统一** — 模块内默认 **`conf/`**；用户覆盖在 userspace。

```text
userspace/
  modules/                            # 根下唯一新增：custom 包
    my_screener/
      conf/…
      locale/…
  system/config/
    modules/<module_info.name>.yaml   # 用户覆盖；一模块一文件；惰性创建
```

- 薄 Facade；内部可复用 ConfigManager merge。
- 格式升级 **非框架责任**；不一致 → 拒绝合并 + 报错 + 可重置；v1 **无** `migrate_prefs` 钩子。
- **不是** strategy/tag 业务 settings；默认不进 execute 指纹。
- UI：设置页按 `group` section；官方 `settings_section` 渲染。

### Custom 模块放置（已拍板）

- custom 包根 = **`userspace/modules/`**。
- typed 扩展仍留现有路径；与 Manager 关系见 A1/C*。

### Module Manager

- 路径：**`core/infra/module_manager`**（`package: core`，`group: system`）。
- 统一发现与状态清单（**全部**模块）；enable/disable **仅 custom**；依赖拓扑校验；失败隔离。
- core/system 在清单中只读。
- 复用 `infra.discovery`。
- 存量 info/locale 迁移：**分批次**。
- **启动装配（已落地）：** `activate_custom()` 按 `list_active` 拓扑对 custom 做 `import` + 可选包根 `activate()`；BFF/CLI 入口调用。失败隔离、不热改 import 图。域 hooks 仍走 EXTENSION_POINTS，不做全局 hook 总线。
- **`typed.*` 不可作 dependencies 目标。**

### BFF / UI（默认采纳草案）

- 协议稿（可改）：[`PROTOCOL.md`](./PROTOCOL.md)（v0.1：`ui`=`type`+展示字段合一；`meta`=接线）。
- API 前缀 **`/api/v1/modules`**（与 FED 一致）。
- 固定路由：catalog / enabled（仅 custom）/ slots / actions / conf。
- 设置页槽（已定）：**`settings_nav`（左）** + **`settings_content?section=`（右）**；内容 type 按模块补。
- 种子 `type`：`nav_item` / `section` / `message` / `text`（展示）/ `button` + `text_input` / `number` / `switch` / `select`；**按模块按需扩**。

### Hooks 形态（已拍板方向）

- **代码：** 独立 **协议基类 / ABC**（可继承，对齐现有 `StrategyHooks` 一类），放在提供扩展点的模块内（或共享 contracts）；**不是**把大段 hook 逻辑堆进 `module_info`。
- **文档：** 另备 **官方扩展点清单**（可挂 `user_extensibility` 或模块 `docs/`），列出可挂点与不可扩展面。
- **`module_info.hooks`：** 仅作轻量声明（有扩展点 / 可选 id 列表），细节以协议类 + 清单文档为准。
- BFF/UI 仍只走固定槽位与 action；不开放任意 hook 注册路由。

### ntq_external

- **`package: custom`** / `group: official`；路径 **`userspace/modules/ntq_external`**（`import userspace.modules.ntq_external`）；经 `devcli pu` 打进安装 zip。
- 默认 `enabled=true`；关闭后会员 AI / 反馈 / 官网包拉取 / trace 登记等走软降级。
- UI 门禁（非 hooks）：关闭后隐藏顶栏 MemberStrip、设置「会员」导航；`infra.membership` 本地凭证文件仍保留。
- `modules.agent` / `bff` **不**硬依赖本模块（禁 core→custom）。

### 位置 × package（双重校验）

- 声明的 `module_info.package` **必须**与物理根一致；仅声明不够。
- `userspace/modules/**` → `custom`；正式 `core/**` 模块根 → `core`。
- 不一致 → Manager `health=error`（`package_location_mismatch`），不可启用。

### `group`（已定）

- **每模块只能一个**；自由标签做 UI section（约定：`core` / `system` / `official` …）。
- **不**强制等于 `package`（`package` 只表达开关权）。
- UI：同名 `group` 归到同一 section。

---

## 待澄清 / 待决定 / 待讨论

> 未关掉前不实施主线代码。已关闭项勿再打开，除非改拍板。

### O / G. Override & conf

| ID | 状态 |
|----|------|
| O1–O4、G0、与 settings/指纹/UI 边界 | **已关闭**（见上文已拍板） |

### A / C. 词汇与清单

| ID | 状态 |
|----|------|
| A1 / C1 / C2 | **已关闭**：全模块统一进 Manager；改状态看 package；typed `is_enabled` 收敛到 Manager |
| A2 | **已关闭**：core vs system 仅归属标签 |
| A3 | **已关闭**：1 目录 = 1 开关 |
| C3 | **已关闭**：`userspace/modules/` |

### B. 可开关第二维

| ID | 状态 |
|----|------|
| B1 / B2 | **已关闭** |

### D. 版本与发版

| ID | 状态 |
|----|------|
| D1 | **已关闭**：无根级 VERSION 第二真相；info 为字段 SSOT；core/system 的 version 必须一致 = 发行 core 版本 |
| D2 / D4 | **已关闭** |
| D3 | **已关闭**：core/system 文档文首强制 = info.version |

### E. Dependencies

| ID | 状态 |
|----|------|
| E1 | **已关闭**：禁 core/system → custom |
| E2 | **已关闭**：允许 custom→custom；拓扑；enable 校验；disable 确认后带下游 |
| E3 | system↔core 方向写入标准 | 随标准补，不挡开工 |

### F. Locale

| ID | 问题 | 状态 |
|----|------|------|
| F0 | 目录、`t()`、必有 `en`、全局模块 | **已关闭** |
| F1 | 放 `core/infra/locale` | **已关闭**（见上文理由） |
| F2 | 文案文件：仅扁平 JSON，禁止嵌套 | **已关闭** |
| F3 | 中文用 BCP 47 **`zh_hans` / `zh_hant`**（script，非地区码）；互不 fallback，只回 `en`；**产品当前只出站 en + zh_hans** | **已关闭** |
| F4 | **不强制** key 前缀；撞键后写覆盖 + 告警 | **已关闭** |
| F5 | 最终缺 key → 返回 key | **已关闭**（按上文） |
| F6 | BFF 先 `t()`，FED 首期不第二套 i18n | **已关闭** |
| F7 | 当前语言在 userspace prefs/config | **已关闭** |
| F8 | 首期不含 agent wiki 长文 | **已关闭** |

### H. Hooks / BFF

| ID | 状态 |
|----|------|
| H3–H5 | **已关闭**：`/api/modules`、设置页槽位、三种 kind |
| H1 / H2 | **已关闭方向**：协议基类可继承 + 扩展点清单文档；info 仅轻量声明 |
| H6 / H7 | conf 路由与运行时装配细节 | **部分落地**：`ModuleManager.activate_custom()`（拓扑 import + 可选 `activate()`）；槽位发现 / 域 hooks 通用化仍后置 |

### I. Group

| ID | 状态 |
|----|------|
| I1 / I2 | **已关闭**：自由命名、单值、UI 同名同 section；无需枚举终表 |

### J. License

| ID | 状态 |
|----|------|
| J1 / J2 | 推迟 |

### K. 工程

| ID | 状态 |
|----|------|
| K1 | **已关闭**：`core/infra/module_manager` |
| K2 | **已关闭**：分批迁移 |
| K3 | `devcli p` 检查表 | 随标准 |

---

## 下一步

1. ~~回写标准 / 模板~~ **已做**（`CORE_MODULE_STANDARDS` 1.3.0、模板、`module-doc-standard` 字段名）。  
2. 官方扩展点清单：见 [`EXTENSION_POINTS.md`](./EXTENSION_POINTS.md)。  
3. 排期实施主线 1（Manager + Locale）；存量 info 迁移与 `devcli p` 闸门升级放在主线 2（标准已先行，存量尚未批量改）。

---

## 与旧文档的关系

| 文档 | 关系 |
|------|------|
| [BOUNDARY.md](./BOUNDARY.md) | 红线有效；package 语义以本文为准 |
| [TODO.md](./TODO.md) | 未关闭项索引 |
| [CUSTOM_MODULE_CONTENT.md](./CUSTOM_MODULE_CONTENT.md) | custom 包内 tables/contracts/adapters 等布局与发现；扁平 extensions 迁移 |
| [EXTENSION_POINTS.md](./EXTENSION_POINTS.md) | hooks / 扩展点清单 |
| 各模块 DECISIONS | 落地时再写 |

---

## 关闭开放问题的方式

1. 对话拍板 → 写入「已拍板」→ 表内标已关闭。  
2. 更新 TODO /（若动红线）BOUNDARY。  
3. 非推迟开放问题关清后，再开主线 1 代码。  
