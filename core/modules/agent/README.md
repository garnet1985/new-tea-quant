# Agent（modules.agent）

自然语言驱动 NTQ 的 AI 助手。**0.6.2**（版本跟 core）；产品 BFF 已走本模块（`agent_legacy` 仅归档对照）。

整轮：`RunLoop` → 门卫 → `infra.loop.runner`（root queue → intents）→ present → 落盘 / 猫粮；UI 异步走 `start_run` / `get_run_progress`。

## 指导原则

见 [docs/CONCEPTS.md](./docs/CONCEPTS.md)。

## 相关文档

- [概念与运作](./docs/CONCEPTS.md)
- [架构](./docs/ARCHITECTURE.md)
- [设计与决策](./docs/DECISIONS.md)
- [用户指南](./docs/USER_GUIDE.md)
- [公开 API](./API.md)
- [术语表](./glossary.yaml)
