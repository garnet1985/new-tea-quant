# ModuleManager API

**模块：** `infra.module_manager` · **版本：** `0.6.0`

**最低支持核心版本：** `0.6.0`

## 入口

`from core.infra.module_manager import ModuleManager`

| 方法 | 说明 |
|------|------|
| `list_modules()` | 全部 `ModuleRecord` |
| `catalog()` | BFF 用清单 dict 列表 |
| `get(name)` | 单模块；不存在 `None` |
| `find_dir(name)` | 模块根目录 |
| `is_enabled(name)` | 是否启用 |
| `set_enabled(name, enabled)` | **仅 custom**；否则 `ValueError` |

类型见 `contracts.ModuleRecord`。
