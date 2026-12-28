# Project Context — 架构

**模块：** `infra.project_context` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

## 职责与边界（结论）

`infra.project_context` 提供 NTQ 的「我在哪、有哪些配置、配置怎么读与合并」的统一答案：项目根与语义目录、约定式配置发现、默认与用户配置合并。
**核心设计：** Facade 模式。包根只导出 `ProjectContext`；类型与常量走 `contracts` 或 `ProjectContext.types`；`PathManager` / `ConfigManager` / `DiscoveryManager` 为内部实现。
- 单一入口：`ProjectContext` + namespace（`path` / `config` / `meta` / `cache` / `discovery` / `types`）
- `has_base_data`：是否已有日 K。这是框架能否开工的门禁，不是策略规则。实现懒读 K 线表，失败视为没有。
- 稳定路径构造，避免业务硬编码相对路径
- 统一 `core/default_config` 与 `userspace/system/config` 的发现与合并语义

**职责（In scope）**

- 根目录检测与缓存；userspace 环境变量与 `.ntq/userspace-path.json` 覆盖
- 基于 `pathlib.Path` 的语义路径 API（含 `coerce_strategy_folder`、`get_backup_data_directory`）
- 约定式配置发现与可覆盖加载
- JSON 配置加载与合并（含 database / data 专项）

**边界（Out of scope）**

- 业务领域逻辑（策略、数据源规则等）
- 数据库连接或 Worker 进程生命周期
- 通用文件发现 IO（见 `infra.discovery`，含 `find_in_tree`）

---

## 依赖（结论）

- 无 YAML 级外部模块依赖；标准库为主
- `ProjectContext.meta.core_info` 读 `core/system.json`（不 import `core.system`）

---

## 架构图

```text
对外：
  ProjectContext
    ├── path / config / meta / cache / discovery / types
    └── contracts（异常、常量、合并函数）

内部（core/）：
  PathManager · ConfigManager · DiscoveryManager
```

```mermaid
flowchart TB
  subgraph public["公开面"]
    Caller["调用方（modules / infra / BFF）"]
    PC["ProjectContext"]
    Ctx["contracts.py"]
    Caller --> PC
    Caller -.->|异常 / DuckDB 常量| Ctx
    PC --> Types["types（与 contracts 同源）"]
    Types -.-> Ctx
  end

  subgraph ns["静态命名空间"]
    Path["path"]
    Config["config"]
    Meta["meta"]
    Cache["cache"]
    Disc["discovery"]
    PC --> Path
    PC --> Config
    PC --> Meta
    PC --> Cache
    PC --> Disc
  end

  subgraph core["core/（内部）"]
    PathMgr["PathManager"]
    ConfigMgr["ConfigManager"]
    DiscMgr["DiscoveryManager"]
    Merge["ConfigMergePolicies"]
    Path --> PathMgr
    Config --> ConfigMgr
    Config --> Merge
    Disc --> DiscMgr
    DiscMgr --> ConfigMgr
    Meta --> PathMgr
    Cache --> PathMgr
  end

  subgraph data["磁盘布局（只读）"]
    DC["core/default_config"]
    UC["userspace/system/config"]
    US["userspace 语义目录"]
    PathMgr --> US
    ConfigMgr --> DC
    ConfigMgr --> UC
    DiscMgr --> DC
    DiscMgr --> UC
  end

  Meta --> SysJson["core/system.json"]
```

## 主路径

**userspace 在哪。** 按固定顺序找，找到就停。已经写明的路径即使目录还不存在，也按这条用，不会悄悄改回项目里的 `userspace/`。安装时才做可写检查。

```mermaid
sequenceDiagram
  participant Caller
  participant Path as ProjectContext.path
  Caller->>Path: get_userspace_root
  alt 设置了环境变量
    Path-->>Caller: NEW_TEA_QUANT_USERSPACE_ROOT 或 NTQ_USERSPACE_ROOT
  else 安装时写过路径
    Path-->>Caller: .ntq/userspace-path.json
  else 都没有
    Path-->>Caller: 项目下的 userspace
  end
```

**配置怎么合成。** 默认定在 `core/default_config`，同名覆盖放在 userspace。可选配置缺了给空字典；两边都没有的强依赖配置直接报错。

```mermaid
sequenceDiagram
  participant Caller
  participant Disc as ProjectContext.discovery
  participant Disk
  Caller->>Disc: load_overridable_config
  Disc->>Disk: 读默认配置
  Disc->>Disk: 读 userspace 同名覆盖
  alt 至少一侧有文件
    Disc-->>Caller: 合并后的配置
  else 两侧都没有
    Disc-->>Caller: OverridableConfigNotFoundError
  end
```

---

```python
from core.infra.project_context import ProjectContext

root = ProjectContext.path.get_project_root()
folder = ProjectContext.path.coerce_strategy_folder("demo/my_strategy")
backup_data = ProjectContext.path.get_backup_data_directory()
settings = ProjectContext.config.load_core_config("logging")
ids = ProjectContext.discovery.discover_configs("markets")
```

禁止直接依赖内部 Manager：

```python
# ❌
from core.infra.project_context.core.path_manager import PathManager
```

类型与常量：

```python
from core.infra.project_context import ProjectContext

err = ProjectContext.types.OverridableConfigNotFoundError
```

---

## 相关文档

- [API](../API.md)
- [契约测试](../__test__/test_api.py)
- [术语表](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)
