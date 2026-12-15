# Agent — 用户指南

**模块：** `modules.agent` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

产品聊天入口已走本模块。设置页：默认 Provider、补充说明、跨会话偏好。猫粮 Provider（`ntq`）与自备 key 二选一；额度与结算由官网层处理。

常见路径：问身份 / 解释概念 / 搜索行情与文档 / 策略与数据作业。多意图一轮会按队列依次执行后合并回复。

写策略或标签：先出计划卡，你回复「执行」后进入工具环（写文件 → 校验 → 开跑 → 读报告）。一步问答不会建 Task；只有这类多步作业才会挂待确认。

开发调试：`touch userspace/system/agent/lab/enabled`（或 `NTQ_AGENT_DEBUG=1` / `NTQ_AGENT_LAB=1`）后，回合会写 `lab/chains.jsonl` / `lab/runs.jsonl`，API 回包带 `debug`（route / chain_ids）。总门与 search/explain 二级 nav **默认走大模型**；仅失败或 UT 无 provider 时才正则兜底。勿设 `NTQ_AGENT_NAVIGATOR_MODE=regex`（那是对照臂）。
