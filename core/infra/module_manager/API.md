# ModuleManager API

**模块：** `infra.module_manager` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

## 入口

`from core.infra.module_manager import ModuleManager`

类型：`from core.infra.module_manager.contracts import ModuleRecord, DependencySpec, UnmetDependency, DisablePreview`

| 方法 | 说明 |
|------|------|
| `list_modules()` | 全部 `ModuleRecord`（含坏包占位） |
| `list_active()` | 启用且 `health==ok`，按装配拓扑 |
| `catalog()` | BFF 用清单 dict（含 `dependencies` / `root`；**含**撞名败者 `health=error`） |
| `get(name)` | 单模块（同名优先 `health=ok`）；不存在 `None` |
| `find_dir(name)` | 模块根目录（仅 `health==ok`） |
| `is_enabled(name)` | 是否启用 |
| `is_available(name)` | 启用且健康 |
| `activation_order(...)` | 装配序：正向拓扑（依赖在前） |
| `activate_custom()` | 按 `list_active` 装配启用的 custom：`import` + 可选 `activate()`；失败不抛 |
| `dependencies_of(name)` | 直接依赖 `DependencySpec` 列表 |
| `dependents_of(name, enabled_only=False)` | 直接下游模块名 |
| `unmet_dependencies(name)` | 启用前检查；空 = 可 enable |
| `preview_disable(name)` | 关闭预览；不存在 `None` |
| `set_enabled(name, enabled, *, cascade=False)` | **仅 custom / typed**；见下 |
| `register_typed_backend(backend)` | 业务模块注册 typed 开关适配器 |
| `typed_name(kind, key)` | → `typed.<kind>.<key>` |

## typed 扩展

| 名字 | 存储 | 注册 |
|------|------|------|
| `typed.post_process.<key>` | `post_processor.json` | `post_process.manager_bridge` |
| `typed.strategy.<key>` | `settings.py` `is_enabled` | `strategy.manager_bridge` |
| `typed.tag.<key>` | `settings.py` `is_enabled` | `tag.manager_bridge` |

均 `package=custom` 可关；BFF 启动时 `wire_module_manager()`；Facade `set_enabled` 走 Manager。

## 位置 × package

`module_info.package` 必须与物理根一致，否则 `health=error`（`package_location_mismatch`），不可启用：

| 位置 | 期望 package |
|------|----------------|
| `userspace/modules/**` | `custom` |
| 正式 `core/**` 模块根 | `core` |

扫描只覆盖正式模块根（`core/modules/*`、`core/infra/*`、ui/bff/tables + `userspace/modules`），**不含** `init_userspace/assets` 等打包树。

**撞名：** 先扫到且健康的保留；后来者仍出现在清单里（同 `name`、`health=error`、`health_detail` 含 kept/ignored 路径），并 `logging.warning`——**不中断**进程。请改败者的 `module_info.name`。

**缓存：** `scan_modules` 默认短 TTL（约 2s）；`set_enabled` / `save_enabled_map` 立即失效。显式传入 `enabled_map=` 时不走缓存。

## 装配序 / 启动装配

`activation_order(enabled_only=True, healthy_only=True)` → 模块名列表，**依赖在前**。  
`list_active()` 同过滤条件并返回 `ModuleRecord`。Locale 文案合并已按此顺序。

`activate_custom()`（BFF / 用户 CLI 启动时调用）：

- 仅 `package: custom` 且启用、健康的**代码**模块（跳过 typed）
- 从 `root` 映射 `userspace.modules…` → `importlib.import_module`
- 若包根有可调用 `activate`，则调用；否则只 import
- 单模块失败记日志并继续；同进程不重复装配
- **不是**全局 hook 总线；域 hooks（Strategy / Tag / …）仍见扩展点清单

## typed 依赖

`typed.*` **不可**作为 `module_info.dependencies` 目标；其 `unmet_dependencies` / cascade 在 Manager 侧恒空旁路。开关只投影原存储。

## `set_enabled` / 预览

- **开**（`enabled=True`）：依赖未满足 → `ValueError("dependencies_unmet:…")`
- **关**且存在启用中的 custom 下游：
  - `cascade=False` → `ValueError("cascade_required:a,b,…")`（先 `preview_disable` 再确认）
  - `cascade=True` → 按 `will_disable` 逆拓扑连带关闭（下游先、本模块最后）
- 无下游时可直接关，无需 `cascade`

`DisablePreview.to_dict()`：`module` / `will_disable` / `cascade` / `requires_confirm`

## 错误码

| `ValueError` | 含义 |
|--------------|------|
| `module_not_found` | 无此模块 |
| `module_not_custom` | `package: core` 不可改 |
| `dependencies_unmet:name:reason,…` | 无法 enable |
| `cascade_required:a,b,…` | 须确认连带关闭 |

`UnmetDependency.reason`：`missing` / `disabled` / `unhealthy` / `version_too_low` / `core_too_old` / `forbidden_edge`

## BFF

- `GET /api/v1/modules/{name}/disable-preview`
- `PUT /api/v1/modules/{name}/enabled` body：`{ "enabled": bool, "cascade"?: bool }`
