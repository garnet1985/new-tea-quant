# ModuleManager API

**模块：** `infra.module_manager` · **版本：** `0.6.0`

**最低支持核心版本：** `0.6.0`

## 入口

`from core.infra.module_manager import ModuleManager`

类型：`from core.infra.module_manager.contracts import ModuleRecord, DependencySpec, UnmetDependency, DisablePreview`

| 方法 | 说明 |
|------|------|
| `list_modules()` | 全部 `ModuleRecord`（含坏包占位） |
| `catalog()` | BFF 用清单 dict（含 `dependencies`） |
| `get(name)` | 单模块；不存在 `None` |
| `find_dir(name)` | 模块根目录（仅 `health==ok`） |
| `is_enabled(name)` | 是否启用 |
| `dependencies_of(name)` | 直接依赖 `DependencySpec` 列表 |
| `dependents_of(name, enabled_only=False)` | 直接下游模块名 |
| `unmet_dependencies(name)` | 启用前检查；空 = 可 enable |
| `preview_disable(name)` | 关闭预览；不存在 `None` |
| `set_enabled(name, enabled, *, cascade=False)` | **仅 custom**；见下 |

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
| `module_not_custom` | core/system 不可改 |
| `dependencies_unmet:name:reason,…` | 无法 enable |
| `cascade_required:a,b,…` | 须确认连带关闭 |

`UnmetDependency.reason`：`missing` / `disabled` / `unhealthy` / `version_too_low` / `core_too_old` / `forbidden_edge`

## BFF

- `GET /api/v1/modules/{name}/disable-preview`
- `PUT /api/v1/modules/{name}/enabled` body：`{ "enabled": bool, "cascade"?: bool }`

## 尚未落地

- 装配/拓扑激活序
