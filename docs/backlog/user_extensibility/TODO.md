# 用户扩展能力 — 未完成（指向 0.8.0）

**边界：** [BOUNDARY.md](./BOUNDARY.md)  
**设计 SSOT：** [DESIGN.md](./DESIGN.md)  
**Custom 内容：** [CUSTOM_MODULE_CONTENT.md](./CUSTOM_MODULE_CONTENT.md)  
**排期：** 向 **0.8.0**。语义澄清已基本收口。

---

## Custom 模块内聚扩展（extensions → modules）

契约：[CUSTOM_MODULE_CONTENT.md](./CUSTOM_MODULE_CONTENT.md)；Agent lanes：[../agent_0_6_2/WORK_LANES.md](../agent_0_6_2/WORK_LANES.md)。

- [x] 设计页：三词表、包内目录、发现顺序、迁移动线、out-of-scope（series_relation / custom 内 agent tools）
- [x] 回链 DESIGN / TODO / EXTENSION_POINTS / WORK_LANES
- [x] 发现聚合：`ModuleManager.list_content_roots`（仅启用 custom；无扁平兼容）
- [x] post_process 列举/加载走聚合根（引擎仍 core）
- [x] tables / data_contract / data_source 发现与脚手架目标模块
- [x] Agent / 脚手架：写入指定 custom 子树（须 `module`；无扁平 extensions 兼容）
- [x] tags → `userspace/tags/`（运算资产根；无旧路径兼容）
- [x] 官方演示包 `ntq_demo`：迁入标明的表 / 契约 / 后处理 / other_provider_demo
- [x] 发现调用点：ContractIssuer / BFF / strategy·tag·series_relation 统一 `list_content_roots`（去掉 extensions 单根）
- [x] 脚手架种子 → `userspace/system/templates/`（tables / contract / post_process / ds / series / strategy / tag）
- [x] Agent 本机覆盖 → `userspace/system/agent/`（非 custom 模块）
- [x] `llm_providers` → `userspace/system/config/llm_providers/`
- [x] 产品 data_source → 官网续传（`ntq_external/data_source`）
- [ ] 迁移手册/脚本：搬现有扁平扩展进所选模块（可选）
- [x] 序列关系场景 → `ntq_series_relation`（引擎仍 core；整包迁 custom 另案）
- [x] 删除 `userspace/extensions/`（无扁平兼容；`get_extensions_root` 已撤）

---

## 现在（文档）

- [x] 主要开放问题已拍板（见 DESIGN「已拍板」）
- [x] D1/D3：`module_info` 为字段 SSOT；core/system version 一致 = 发行 core；文档文首对齐
- [x] Hooks：协议基类可继承 + 扩展点清单文档；info 仅轻量声明
- [x] 回写 `CORE_MODULE_STANDARDS` 指标 4/11 + `module_info` 模板 + 文档规范文首字段名
- [x] 官方扩展点清单：[`EXTENSION_POINTS.md`](./EXTENSION_POINTS.md)
- [x] 存量 core `module_info` 对齐 0.6.0 新 schema；旧 changelog → `docs/changelog_history.yaml`
- [x] 各模块脚手架：`locale/en/messages.json`、`conf/defaults.yaml`、`constants/`（勿用 `const/` 包名）
- [x] **分批抽取 conf/constants**：必要可调项 → `conf/defaults.yaml`（模块内薄加载）；内部常量 → `constants/`；跨模块常量/枚举 → 根 `const.py`
- [ ] 余下深层字面量 / agent·BE·setup 大块：择机续抽（见 module_cleanup backlog）
- [x] **locale 文案抽取**（产品主路径 FED 已收口；help/高级页等后置；setup 步骤名 FED 按 id 映射，BE `meta.json` 仍作 fallback）
- [x] FED 壳续扩：`useLocaleMessages` + 设置页标题/面包屑/槽位 chrome（`ui.settings.page.*` / `ui.settings.slot.*`）
- [x] 设置面板正文：`feedback` / `membership` / `system` / `ai` / `agent` / `database` / `data` / `cache`（en/zh_hans）
- [x] 顶栏主导航：`useAppNavItems` + `ui.nav.*`（含高级功能子菜单 / 文档 / 反馈 / 设置）
- [x] 次要壳：`ui.shell.*`（AppBrand / 语言切换 / 版本更新提示 / UpdateCompletion / MemberStrip / JobPipeline dock+watch）
- [x] 策略设计首批：`ui.strategy.step.*` / `ui.strategy.list.*` / `ui.strategy.design.*`（列表页 + layout/meta/stepper/执行面板壳）
- [x] 策略选股：`ui.scan.*`（设置/列表/报告/明细/presenter 列；en/zh_hans）
- [x] 决策模拟：`ui.decision.*`（会话 / 报告 / 持仓·投资 / play 全文 / decisionStep / format·calendarWidgets）
- [x] 策略 workbench：`ui.strategy.meta.*` / `ui.strategy.wb.*` / `ui.strategy.report.*`（toast·冲突对话框·报告壳/对比）
- [x] 策略设置壳 + 导入 + 免责：`ui.strategy.settings.*` / `import.*` / `disclaimer.*`（accordion 标题）
- [x] 策略 editorSchemas：`ui.strategy.schema.*`（core/data/meta/portfolio/sampling/simulation/goal + summary；builders 接 `t`）
- [x] 策略报告：`ui.strategy.report.*`（可见标签 + tip builders + 生命周期表/图 + 单股审阅）
- [x] 欢迎页 + 安装向导：`ui.welcome.*` / `ui.setup.*`（含步骤 name/description 按 id 映射；BFF meta 作 fallback）
- [x] `devcli.py p` 按新字段校验（`package`/`group`/`min_core_version`/`locale/en`；弃用 `compatible_core_versions`）
- [x] BFF↔FED 协议稿：[`PROTOCOL.md`](./PROTOCOL.md)（v0.1；扩容=按 core 模块按需）
- [x] FED：NumberField + 薄 `moduleProtocol` 解析器（种子 type）
- [x] FED：设置页挂 `settings_nav` + `settings_content`
- [x] BFF：`/api/v1/modules/slots/*` + 薄 catalog；`infra.ai` 首个真实 content 贡献（挂官方 AI 页）
- [x] conf GET/PUT + `conf_bind`（`infra.ai` 已通；写 `userspace/system/config/modules/infra.ai.yaml`）
- [x] conf/槽位：**默认不暴露**内部 tunables；`infra.ai` complete 演示也已从产品设置页收回（slots 文件保留，贡献者列表空；产品化后再挂）
- [x] Module Manager 薄运行时（扫描 + catalog + custom enabled）；BFF catalog/enabled 已接
- [x] Module Manager：依赖读模型（parse / deps_of / dependents_of）+ enable unmet 闸门
- [x] Module Manager：disable 预览 + cascade 连带关闭（逆拓扑）；BFF `disable-preview` + `cascade`
- [x] FED 设置页「模块」：catalog 列表 + custom 开关 + cascade 确认对话框
- [x] modules catalog 出站 locale：`{name}.module_title` / `module_description`（缺词条回落 info）
- [x] ntq_external → `package: custom`：gate + 调用方软降级；agent/bff 去掉硬依赖
- [x] ntq_external → `userspace/modules/` + `devcli pu` 进 zip；位置 × package 双重校验
- [x] Module Manager：装配序 `activation_order` / `list_active`；Locale 按拓扑合并文案
- [x] Module Manager：启动装配 `activate_custom()`（BFF/CLI）；custom `activate()` 约定；ntq 经此登记 trace
- [x] typed `is_enabled` 收敛：`post_process` / `strategy` / `tag` → `typed.*` 适配器 + Manager 写路径
- [x] 槽位声明式发现：`ui/settings_slots.yaml` → BFF 聚合（Python 贡献者可选；ai 演示仍不挂产品）
- [ ] 域 hooks 与 Manager 更深衔接（仍以 EXTENSION_POINTS typed 路径为主；非全局 hook 总线）— **仅当**要让 `userspace/modules` 包冒充 strategies/tags 根时才需要；两套根可长期并存
- [x] Locale 运行时（`infra.locale` + BFF slots `t()`）；`infra.ai` 首批文案
- [x] 去掉 FED demo 回退
- [x] 语言切换：`GET/PUT /api/v1/locale` + header 最右切换器（产品仅 en / zh_hans）
- [x] FED 壳首批：`GET /api/v1/locale/messages?prefix=` + 设置页官方导航文案（`ui.settings.nav.*`；en/zh_hans）
- [x] 产品兜底中文：`FALLBACK_LANG` / `PRIMARY_LANGS`（zh_hans 在上）+ demo `loc()` 补齐；特征标签列表壳 `ui.tag.list.*`

---

## 展示文案全量审查（2026-12-04）— 未完成

**规则：** 产品壳 / 目录 / 状态 → `Locale.t`（BFF 优先）或 FED `t(key, 中文fallback)`；userspace 声明/settings → `loc(zh_hans=…, en=…)` + `resolve_localized`。兜底 `zh_hans`；切换器中文在上。

### P0（切语言立刻露馅）

- [x] **高级页 FED 整页硬编码中文**（无 `useLocaleMessages`）：
  - 数据源 `dataSourceListPage.js`（~50）
  - 序列关系 `seriesRelationPage/*`（~120）
  - 后处理 `postProcessPage.js`（~35）
  - 数据契约 `dataContractListPage.js`（~20）
- [x] **标签可视化** `tagVisualization.js`（~25）
- [x] **BFF 策略设置选项目录**：allocation/sampling/risk/simulation → `Locale.t`（market_rules 已接）
- [x] **数据源目录**：`display_names` / `renew_type` / freshness 状态 → `Locale.t`
- [x] **内置 data_contract declaration**（~24）`display_name`/`description` → `loc()`
- [x] **Setup 表单 field.label**：FED `ui.setup.field.*` 按 field key 映射
- [x] 会员/凭证 BFF → `Locale.t`；currency 用 `catfood` 码（壳侧再译）

### P1（次要产品面）

- [x] 助手坞 `assistantChatDock` + `pendingStream`（+ reply stream / typewriter）
- [x] 归因/滚动报告 `attributeReport` / `rollingReport`
- [x] 决策/报告图表标签（BFF `decision_dto` / stock_detail / chart catalogs + FED `ui.chart.*`）
- [x] 任务进度文案（tag/strategy/scan/data_source/setup progress labels）
- [x] 隐私/更新/coming-soon / feedback overlay / versionPick
- [x] 策略设计零散硬编码（decisionStep / dataEndTruncation / scan 准备文案 / period / settingsDiff）
- [x] `series_relation` discovery 对 `display_name` 补 `resolve_localized`
- [x] 缺词条策略：`Locale.t` / FED 只查当前语言；缺 → `⟪key⟫`（不再静默回落中文）

### P2 / 样例尾巴

- [x] userspace：`series_relation` 三条 `label`（LPR/Shibor）已 `loc`
- [ ] userspace：`post_processor.json` 的 `name` 四份 — JSON-only SSOT（`PostProcessorLoader` 直读 `name` 字符串，无 `loc`/settings 旁路）；需 loader 支持或拆 display 字段后再做
- [ ] schema 字段 `description`（仅当 UI 展示再包 `loc`；现多数不进壳）
- [x] 校验/错误 detail 高流量批次：`bff.settings.*` / `bff.platform.*`（~50；非穷尽）
- [x] ntq-ui 默认中文 fallback（无 props 时）→ `ui.ntq.*` + 复用 `ui.shell.member.*`

### 已相对干净

- 策略列表 / 制定壳 / scan / decision 主路径 / settings 面板 / welcome+setup 步骤名 / tag **列表**壳
- userspace demo 策略·标签 settings 的 `loc()`（无 `[EN]` 残桩）

---

## 实施主线

1. Module Manager + Locale  
2. 存量 info + locale 分批  
3. conf + override  
4. BFF/UI 协议 + 最小 UI  
5. **展示文案收口**：先 P0 高级页 FED + BFF 选项/目录，再 P1  

---

## 明确推迟 / 不做

- 可关 core/system；`optional`；框架 conf 自动迁移  
- 全局 event / 任意 UI template / 远程模块市场  
- locale 格式化；agent wiki 首期 i18n  
- Apache / ntq 商用 license  
- agent tool `description=`（给 LLM，非 FED 壳）  

