# 官方扩展点清单

**地位：** Hooks / 协议扩展面的文档 SSOT（与 `module_info.hooks` 轻量声明互补）。  
**边界：** [BOUNDARY.md](./BOUNDARY.md) · 设计见 [DESIGN.md](./DESIGN.md)「Hooks 形态」。

> 注入点在哪，扩展面就在哪。未列出的面 = **故意不可扩展**（勿另开全局 event / 任意路由）。

---

## 可挂扩展点（协议基类）

| ID | 提供模块 | 协议 / 基类 | userspace 约定 | 说明 |
|----|----------|-------------|----------------|------|
| `strategy.hooks` | `modules.strategy` | `StrategyHooks`（`core/modules/strategy/core/hooks/base.py`） | `userspace/strategies/<name>/` | 机会判定、日历切片、组合入选等；**运算资产**，非 custom 模块 |
| `tag.hooks` | `modules.tag` | `TagHooks`（`…/engines/shared/hooks/tag_hooks.py`） | `userspace/extension/tags/<name>/tag.py` | `to_entity_list` / `calculate_tag` / `on_calendar_asof`；**运算资产** |
| `data_source.hooks` | `modules.data_source` | `DataSourceHooks`（`…/hooks/base.py`） | `userspace/extension/data_source/handlers/<name>/` 或 custom 模块 `core/data_source/handlers/<name>/` | 更新流水线可改步骤；见 [CUSTOM_MODULE_CONTENT.md](./CUSTOM_MODULE_CONTENT.md) |
| `post_process.adapter` | `modules.post_process` | `BaseAdapter`（`contracts.BaseAdapter`） | `userspace/extension/adapters/<name>/` 或 custom 模块 `core/adapters/<name>/` | 扫描后处理适配器；引擎留 core |

> **tables / data_contract / post_processors / series_relation / tags：** 默认在 `userspace/extension/<kind>/`；custom 模块自带同类内容放在 `<module>/core/<kind>/`。发现经 `ModuleManager.list_content_roots`。

## UI / conf 扩展面（非 hooks，走 BFF 槽位）

| ID | 协议 | 说明 |
|----|------|------|
| `settings_nav` | [PROTOCOL.md](./PROTOCOL.md) | 设置页左侧导航；模块 ``ui/settings_slots.yaml`` → BFF 聚合 |
| `settings_content` | 同上 | 右侧内容；可 `conf_bind`；同文件 `settings_content.<section>` |
| `modules.conf` | `GET/PUT /api/v1/modules/<name>/conf` | 模块 conf 覆盖（defaults ⊕ userspace） |

发现规则：只收集 `ModuleManager.list_active()` 中存在 `ui/settings_slots.yaml` 的模块；官方面板 section 不抢 nav。

## 明确不可扩展（摘要）

| 面 | 原因 |
|----|------|
| 任意注册 HTTP / 改官方路由树 | UI 只进固定 slots |
| 全局 event 总线改主路径 | BOUNDARY：event 仅旁路 |
| 关闭 `package: core` | 仅 `custom` 可 disable |
| 远程注入 HTML/React | 已否决 |
| agent wiki 长文 i18n | 首期不做 |

## 维护

- 新增协议基类时：**先**改本表，再在提供方 `module_info.hooks` 作轻量声明（如 `provides: [strategy.hooks]`）。
- 细节与方法签名以代码 / 模块 API 为准；本表只索引「有哪些点」。
