# Agent BFF：`platform/agent` 编排

**模块：** `bff` · **版本：** `0.2.2`

**最低支持核心版本：** `>=0.5.0`

浏览器经本域访问 `modules.agent_legacy`（Provider：`ntq` 或某一个自备）。补全经 agent `complete_result`：`ntq` 走 `ntq_external`，自备走 `infra.ai`。

## 与 infra.ai 的分界

| 入口 | 用途 |
|------|------|
| `POST /v1/agent/run/start` + `GET …/run/progress` | UI：异步一轮 + 心跳轮询 |
| `POST /v1/agent/run` | 同步一轮（CLI/兼容） |
| `GET /v1/agent/quota` | 会员猫粮余额 |
| `GET /v1/ai/providers` | 仅供应商/密钥（见 [`ai.md`](./ai.md)） |

## 路由

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/v1/agent/quota` | 会员猫粮快照 |
| POST | `/v1/agent/run` | 同步一句 → Agent（CLI/兼容） |
| POST | `/v1/agent/run/start` | 异步开一轮，立刻 `turnId` |
| GET | `/v1/agent/run/progress` | `?turnId=` 心跳进度；完成带 reply |
| POST | `/v1/agent/session/clear` | 清空本机会话 |
| GET\|POST | `/v1/agent/session/history` | 最近对话 |
| GET\|PUT | `/v1/agent/settings` | 默认 Provider、补充说明、跨会话偏好 |

产品 UI 用 **start + progress 短轮询**（约 1s），不要挂长同步 `POST /run`——开发代理会掐断长连接，而后台仍在跑。

### POST `/v1/agent/run/start`

```json
{
  "content": "帮我看看资金报告",
  "sessionId": "default",
  "providerId": "ntq"
}
```

回包含 `turnId` / `status=running`。随后 `GET /v1/agent/run/progress?turnId=…`：`alive`/`updatedAt` 心跳；`completed` 时带 `reply` / `catfoodSpent`；`failed` 带 `error`。

### POST `/v1/agent/run`（同步）

同 body；阻塞到整轮结束。`providerId` 省略或 `ntq`：打 Website。其他 id：用户自备供应商。
