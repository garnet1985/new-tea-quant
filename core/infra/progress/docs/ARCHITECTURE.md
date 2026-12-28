# Progress — 架构

**模块：** `infra.progress` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

本模块把进度写成文件。根节点和每一层 steps 是同一种节点。界面和 PHP 读文件里的 ratio。另提供无业务语义的频道快照（`Progress.channel`），供策略 / 标签等模块约定自己的 channel 名。

---

## 职责与边界（结论）

**负责**

- 按节点 id 更新进度树，并写入 `userspace/system/.ntq/tmp/progress/{根id}.json`
- 频道化 job 快照：`progress/{channel}/{file_key}.json`（`Progress.channel`）
- 在写入时算好每个节点的 ratio
- tick 时打一行日志
- 读取最新内容；合并短时间内的重复写盘

**不负责**

- 不保存任务结果、机会列表或失败日志
- 不替调用方决定业务步骤的含义
- 不在内部用定时器把进度往前推
- 不定义 strategy / tag 等业务 channel 名（见 [DEC-04](./DECISIONS.md#dec-04)）

**依赖方向**

- 允许：`infra.project_context` → userspace `tmp/progress` 根路径
- 禁止：本模块不 import `core.modules`；业务 channel 名留在各业务模块

---

## 模块结构图

```text
core/infra/progress/
├── progress.py              # Facade Progress + channel + tree
├── contracts.py             # ProgressNode
├── core/
│   ├── store.py             # 树形进度：内存索引 + 延迟写盘
│   ├── channel_store.py     # 频道快照：即时原子写
│   ├── tree_util.py         # safe_id / child_id / deepest
│   ├── progress_constants.py
│   └── paths.py
├── __test__/
└── docs/
```

---

## 架构图

```mermaid
flowchart TB
  subgraph callers [调用方]
    Biz[业务长任务]
    Poll[BFF / UI / PHP 轮询]
  end

  subgraph facade [progress.py]
    P[Progress]
    CH[Progress.channel]
    TR[Progress.tree]
    T[Progress.types.Node]
  end

  subgraph core [core/]
    ST[store.py]
    CS[channel_store.py]
    TU[tree_util.py]
    PC[progress_constants.py]
    PD[paths.resolve_progress_directory]
  end

  Biz -->|start tick finish| P
  Biz -->|write read| CH
  Biz -->|safe_id deepest| TR
  Poll -->|read latest| P
  Poll -->|channel.read| CH
  P --> ST
  CH --> CS
  TR --> TU
  ST --> PD
  CS --> PD
  ST --> PC
  PD --> CTX[infra.project_context]

  subgraph tree [树形进度落盘]
    MEM[(_BY_ROOT 内存索引)]
    FL[daemon flush 线程]
    TJ["{root_id}.json"]
    ST --> MEM
    ST --> FL
    FL --> TJ
    MEM -.->|mtime 变更时重载| TJ
  end

  subgraph chdisk [频道快照落盘]
    CJ["{channel}/{file_key}.json"]
    CS --> CJ
  end
```

---

## 主路径

树形进度：连续刷新先改内存，过一小段再合并写成一个文件。同一进程里读，立刻看到最新的树。

```mermaid
sequenceDiagram
  participant Task as 长任务
  participant Prog as Progress
  participant Disk as 进度文件
  Task->>Prog: start
  Prog->>Prog: 在内存里建这棵树
  loop 每一步
    Task->>Prog: tick
    Prog->>Prog: 改内存并重算百分比
  end
  Prog->>Disk: 合并后写盘
  Task->>Prog: finish
  Prog->>Disk: 写出最终一版
```

频道快照不走这棵树。写入时立刻替换那一个文件，读的时候也不经过内存。策略、标签各自起频道名，本模块不规定这些名字。

---

## 依赖（结论）

- `infra.project_context`：定位 userspace 临时目录下的 `progress` 段

---

## 相关文档

- [README](../README.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
- [快速开始](../QUICKSTART.md)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)