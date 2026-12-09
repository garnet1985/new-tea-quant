# Agent — API

**模块：** `modules.agent` · **版本：** `0.6.2`

门面：`from core.modules.agent import Agent`

与 0.6 门面方法同名（`run` / `list_tools` / `call_tool` / `start_run` / …）。**run/loop 尚未接线**；`list_tools`/`call_tool` 已可用；调用会抛 `AgentError` 并提示使用 `modules.agent_legacy`。

契约：`AgentError`、`ToolSpec`（`contracts.py`）。
