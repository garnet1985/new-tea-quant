# AI 通道 — 决策

**模块：** `infra.ai` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。

---

## DEC-01: infra.ai 不依赖 ntq_external

**是什么**  
本模块禁止 import `modules.ntq_external`；`complete` 只解析本机 `llm_providers`。

**为什么选它**  
官网业务集中在 ntq_external；去掉该模块后核心本机能力应仍可用。

**放弃了什么**  
在 Facade 内「默认走会员」的便利；缺省 `provider_id` 改为选第一个本机已配置供应商。

---

## DEC-02: 用 complete_http 承接业务端点

**是什么**  
公开 `AiChannel.complete_http(base_url, api_key, model, …)`，供会员等业务层注入已解析凭证。

**为什么选它**  
复用消息校验与 OpenAI 客户端，避免 ntq_external 再写一份 HTTP；infra 仍不知道「会员」语义。

**放弃了什么**  
让 `complete(provider_id="ntq")` 继续作为会员入口。

---

## 相关文档

- [ARCHITECTURE.md](./ARCHITECTURE.md)
- [API.md](../API.md)
