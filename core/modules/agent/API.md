# Agent — API

**模块：** `modules.agent` · **版本：** `0.6.2`

门面：`from core.modules.agent import Agent`

与产品同名方法：`run` / `start_run` / `get_run_progress` / `list_tools` / `call_tool` / `clear_session` / `session_history` / `get_settings` / `update_settings` / 偏好读写。

`run`：门卫 → `infra.loop.runner`（root queue → intents）→ present → 落盘 / 猫粮结算。返回 `reply` / `handoff` / `mode` / `catfood_spent` / `balance` 等。

契约：`AgentError`、`ToolSpec`（`contracts.py`）。归档实现仍在 `modules.agent_legacy`。
