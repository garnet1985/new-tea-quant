# Agent worker 步数 / 防死循环 — 未完成

**背景：** 用户反馈单轮做到一半出现「这一轮调用次数已到上限」。原 `PIPELINE_MAX_STEPS=14` 卡的是正经多工具任务，不是死循环。  
**已做（quick win）：** 默认硬顶抬到 **64**（`conf.PIPELINE_MAX_STEPS`）；决策见 `modules.agent_legacy` [`DECISIONS.md` DEC-04](../../../core/modules/agent_legacy/docs/DECISIONS.md)。  
**约定：** 只记未做；做完删行。

| 优先级 | 含义 |
|--------|------|
| P1 | 可观测 + 真·防环，明显改善 UX / 成本 |
| P2 | 设置暴露、软停可续、远端观测 |

---

## P1

### 本轮 step trace（本地）

- 每次 `Agent.run` / worker 循环记录：总步数、工具步 vs nudge/空转步、停因（正常回复 / 触顶 / 重复工具停…）。
- 先落本地（返回字段或会话旁路日志），便于调默认值与排障。

### 重复工具指纹停 / 已试换路

- ~~同一 `tool + arguments` 连续重复 → 停~~ **已做**（连击闸 + `tried_fps`：首次重复软换路 nudge，再重复硬停；同名换参靠 `WORKER_REPEAT_TOOL_NAME_LIMIT`）。
- ~~清扫失忆~~ **已做**（`compact_working_messages` dropped 笔记带 list_dir 等 outcome 摘要）。
- ~~每步可见已试板~~ **已做**（`build_tried_board` 注入「本轮已试工具」供模型自审）。
- ~~工具层 already_done~~ **已做**（`list_dir` / `read_file` 本轮缓存；path 规范化）。
- 仍可加：同一失败结果窗口、软停可续文案与 step trace 对齐。

### 无进展预算（与总量分开）

- ~~`empty_reply` / `no_permission` / zero-heal / 软换路 / already_done~~ **已做**（`WORKER_NO_PROGRESS_LIMIT`；成功新工具清零）。
- 总量保持较大；空转很快掐掉。

---

## P2

### App 设置暴露单轮步数上限

- `get_settings` / `update_settings` + 设置页高级项；用户可调，但不超过产品硬顶。
- 文案标明：越大越费猫粮 / 自备 key 费用。

### 满步软停可续

- 触顶时不要硬抛 `AgentError` 中断体验；回「做到哪了」+ 允许用户说「继续」接着跑（另计一轮或续步策略另定）。

### Trace 送官网做行为观察

- 协议、隐私、聚合看板；比本地 trace 重，勿与 P1 绑死。

### （更后）按业务子阶段拆预算

- 写 → 验 → 跑 → 读 各自预算。需先有子状态机；ROI 低于上面几项，暂不做。

---

## 相关

- 常量：`core/modules/agent/core/policy/conf.py` → `PIPELINE_MAX_STEPS`
- 抛错点：`intents/work/worker_loop.py`（满步 `AgentError`）；legacy 对照仍在 `agent_legacy/.../worker/pipeline.py`
- 清理债总册：[module_cleanup_backlog/TODO.md](../module_cleanup_backlog/TODO.md)
