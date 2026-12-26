# AI 通道 — 设计

**模块：** `infra.ai` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DEC-01](./DECISIONS.md)、[DEC-02](./DECISIONS.md)。

---

## 两条入口

本机补全和注入端点分成两个方法，是为了让这一层只认识「供应商目录」和「一次 HTTP 补全」。

`complete` 从已安装的 `llm_providers` 取地址、模型和密钥。删掉官网业务模块之后，发现供应商、写密钥、对本机端点补全仍然成立。缺省 `provider_id` 时用第一个已配置的本机供应商，因为这一层没有「默认走会员」这回事。

`complete_http` 不查目录。调用方已经有 `base_url`、`api_key`、`model`，本模块只做消息校验和同一份 HTTP 客户端。会员凭证怎么来、猫粮怎么记，留在调用方。这样 HTTP 只写一处，infra 的代码里也不出现会员。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
