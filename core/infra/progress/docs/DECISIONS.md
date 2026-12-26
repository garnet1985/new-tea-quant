# Progress — 决策

**模块：** `infra.progress` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。

---

## DEC-01：设计点 1：所有业务共用一份当前进度

- **采用：** 所有业务共用一份当前进度，只记步骤。
- **理由：** 界面只需要当前正在跑的那一次。错误和结果仍由各业务模块自己的记录保存。
- **放弃了什么：** 一开始就按任务种类分文件。
- **影响：** 后开始的任务覆盖前一份进度。
- **后续：** 设计点 2 改为一个根节点一份文件。本决定不再使用。

---

## DEC-02：设计点 2：同一种节点，按 id 查找

- **采用：** 根和每一层步骤是同一种节点，按 id 递归查找。一个根节点一份文件。
- **理由：** 加字段时只改一种节点。tick 只带 id。
- **放弃了什么：** 根和步骤用两套字段。
- **影响：** 有子节点的 ratio 来自子节点的 weight；叶子才用 done / total。取代 DEC-01。

---

## DEC-03：设计点 3：写盘可以合并

- **采用：** 连续 tick 先改内存，再把最后一版写入。
- **理由：** 解析器不需要每一次 tick 都已经在磁盘上。日志仍在调用当次打印。
- **放弃了什么：** 每次 tick 都替换文件。
- **影响：** 没有定时器去推进进度。进程突然退出会丢掉还没刷出的一次。

---

## DEC-04：设计点 4：频道快照走 Progress.channel

- **采用：** 包根只导出 `Progress`，频道读写挂在 `Progress.channel`，频道名由调用方自定。
- **理由：** 单一入口；基础设施不写业务频道名；tag 可直连，不必依赖 strategy。
- **放弃了什么：** 再导出 `ProgressRecorder`，并把 `strategy-scan`、`tag-run` 等名字写进基础设施。
- **影响：** strategy 若要包一层约定，放在业务模块里，不经 infra 包根导出。

---

## DEC-05：测试复位走门面 `reset_for_tests`

- **采用：** `Progress.reset_for_tests()` 委托内部 `store.reset`；跨模块单测不得深导入 `progress.core.store`。
- **理由：** 包根仍只导出 `Progress`；测试复位是公开契约的一部分（与 `drain` 同级），避免 Facade 侵蚀。
- **影响：** 生产勿调用；`API.md` 标注「仅单测」。

---

## DEC-06：树 id / 最深节点走 `Progress.tree`

- **采用：** `Progress.tree.safe_id` / `child_id` / `deepest`；实现落在 `core/tree_util.py`。
- **理由：** setup / job_pipeline / data_source / strategy / tag 曾各自复制「去路径分隔」与「最深 running」；抽到门面避免再分叉，且不导出第二入口。
- **影响：** 调用方改经 Facade；本分支版本已在 `0.2.3`，不另升号。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
