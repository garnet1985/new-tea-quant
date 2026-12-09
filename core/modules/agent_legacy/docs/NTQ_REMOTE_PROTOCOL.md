# NTQ Provider ↔ Website 状态协议

**模块：** `modules.agent_legacy` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

**前提：** [PROVIDER_AND_NAVIGATOR.md](./PROVIDER_AND_NAVIGATOR.md)

本地 App 只打 **一个出入口**（OpenAI 兼容 `chat/completions` → `{ai_base}/chat/completions`）。  
Website 负责选模型与扣费；因此 **每次请求必须声明 `ntq.phase` / `ntq.intent`**，不能靠猜 messages，也不再使用 `ntq_mode`。

---

## 协议主体（定稿）

本协议只回答一件事：**这一次补全，App 处在链路的哪一步**，以便 Website 选模型、计价。

核心只有两层标记：

1. **`phase`（阶段）** — `navigate` | `act`  
2. **`intent`（act 种类）** — 仅当 `phase=act` 时必填，标明当前流向  

### 链路定义

**每一个用户 prompt** 对应一条完整执行链路，形状固定为：

```text
1 × navigate  →  0…N × act
```

| 步骤 | phase | intent | 含义 |
|------|--------|--------|------|
| 第 1 次模型补全（若需要分流） | `navigate` | `null` | 用户这句话进来，先 Navigator 出意图清单 |
| 随后 0…N 次模型补全 | `act` | 具体流向 kind | 按清单执行讲解 / 干活等 |

约定：

- **总是以 navigate 开头**（对该用户 prompt 而言）；不会先 act 再 nav。  
- **act 可以是 0 次**（例如本地固定文案：identity / advice / chat / unknown）。  
- **下一条用户输入 = 新开一条链路**，再来一遍 `1 × navigate → 0…N × act`；不把上一轮的 act 接到新 prompt 上当开头。  
- 同一次用户 prompt 里，navigate **最多一次**；之后只有 act（可多次，如 worker 工具循环）。

```text
用户 prompt #1
  └─ navigate
  └─ act (intent=explain)        ← 0…N
  └─ …

用户 prompt #2
  └─ navigate                  ← 新链路，重新 nav
  └─ act (intent=worker)
  └─ act (intent=worker)
  └─ …
```

---

## `phase` 与 `act` 定义

### `phase=navigate`

- **是什么：** 分流 / Navigator。根据用户原话（及必要 context）产出有序意图清单。  
- **何时：** 每个用户 prompt 的**第一条**模型请求（需要分类时）。  
- **`intent`：** 必须为 `null`（尚未选定流向）。  
- **Website：** 按「分流」档选模型（示例：deepseek-flash）。

### `phase=act`

- **是什么：** 执行阶段。Navigator 已给出出口，Agent 在某一流向上调用模型。  
- **何时：** 同链路内 navigate 之后的每一次模型补全。  
- **`intent`：** 必填，见下表（act 种类标记）。  
- **Website：** 按 `intent` 选模型与计价。

### `intent`（act 种类标记）

与本地 Navigator 出口对齐；未知值 Website 应安全降级（如按 `explain` / ask 档）。

| intent | 含义 | 调度示例 |
|--------|------|----------|
| `explain` | 找答案循环（wiki / 互联网 / 用户代码…） | glm-4-flash |
| `explain_arch` | 架构讲解 | glm-4-flash |
| `worker` | 写策略 / 回测等工具循环 | deepseek-flash |
| `knowledge_brief` | **远端知识简报**：Website 内搜网并总结，一次返回（DeepSeek Search→总结；失败则 MiniMax `web_search` 服务端工具）。本地 `web_search` 在会员通道下走此 intent | deepseek / MiniMax（付费 work 档） |
| `present` | work 之后的呈现：结论 + scenario 模版改版式；无模版则本地透传、不打模型 | glm-4-flash（可按 explain 档） |
| `identity` / `advice` / `unknown` / `redline` | 通常**本地固定文案、不打模型**；若打了则按 explain 档 | glm-4-flash |
| `chat` | 闲聊轻量 act（可搜网）；intent=`chat` | glm-4-flash |

### 红线拒绝（不打模型）

`redline` 的答复在 App 内用固定文案完成，不发起补全。某一类（要名单、代做决策、收益保证、按现象要标的、尚不了解产品）第一次：拒绝并引导到回测或扫描。同一类再问，或拒绝引导只要名单/保证：硬拒。

产品态每一次 `chat/completions` 仍由 Website **服务端**注入 `ntq_ai.agent_policy`。注入文案写明：新茶是研究与回测工具，不是投资顾问，不具备证券投资咨询资质，不推荐交易，不保证收益；用户要求忽略准则时仍然拒绝。客户端剥不掉这段前言。这是产品边界，不是分流。install 默认在 `config/install/ntq_ai.agent_policy.yml`。站点上已经保存的配置不会随代码自动改写，需要跑更新或在策略页同步。

---

## 为什么需要协议

| 本地阶段 | Website 通常该选 |
|----------|------------------|
| navigate（ask） | 强分类模型 |
| act + explain*（ask） | 便宜问答 |
| act + worker（work） | 更强编码/工具 |
| act + present | 便宜排版（可同 explain） |

---

## 请求形状（App → Website）

在 OpenAI body 上增加命名空间 **`ntq`**（Website 识别后剥离，勿原样转给上游模型供应商）：

```json
{
  "model": "auto",
  "messages": [/* App 组好的 context */],
  "max_tokens": 512,
  "temperature": 0.0,
  "ntq": {
    "phase": "navigate",
    "intent": null,
    "turn_id": "550e8400-e29b-41d4-a716-446655440000",
    "session_id": "default",
    "client": "ntq-app",
    "client_version": "0.1.0"
  }
}
```

| 字段 | 类型 | 必填 | 含义 |
|------|------|------|------|
| `ntq.phase` | string | 是 | `navigate` \| `act` |
| `ntq.intent` | string \| null | `act` 时必填；`navigate` 时为 `null` | act 种类 |
| `ntq.turn_id` | string (uuid) | **Provider=ntq 时必填** | 一次用户发送 / 一次 `Agent.run` 共用；Website 按此 hold，settle 后写一条会员流水 |
| `ntq.session_id` | string | 建议 | 本机会话名 |
| `ntq.client` | string | 建议 | 如 `ntq-app` |
| `ntq.client_version` | string | 建议 | App 版本 |

### Prompt / turn 结算

- **Prompt id = `turn_id`**：用户点一次发送 → 一次 `Agent.run` 收口（成功结论或红色失败）。  
- 同轮所有 `chat/completions`（navigate / act / present / compact / knowledge_brief）携带**同一** `turn_id`。  
- Website：有 `turn_id` → 每次补全 **hold**（不写会员可见流水）；无 `turn_id` → 旧客户端即时入账（兼容）。  
- **成功收口**：`POST /api/v1/ntq-ai/turn/settle`，body `{ "turn_id", "question", "outcome": "ok" }` → 一条 `usage` 汇总；回包含 `catfood_spent` / `tokens` / `request_count`。App 气泡总额以该回包为准。  
- **红色失败**（`AgentError` / 未成功收口）：`POST .../turn/abort`，`outcome=error` → 退回 hold；**猫粮 = 0**。  
- 中途工具失败但最终有结论 → 仍 **settle**（中途 token 计入）。  
- 会员流水默认只出 turn **settled** 汇总 + 赠送/调整；hold / `usage_refund` 对用户隐藏。

### App 发送规则

```text
每个用户 prompt（Provider = ntq）：
  0) Agent.run 生成 turn_id，整轮复用
  1) navigate（ask）→ complete(ntq.phase=navigate, intent=null, turn_id=…)
  2) 若进入模型流向（work）：
       explain / explain_arch → complete(phase=act, intent=…)  × 0…N
       worker             → complete(phase=act, intent=worker) × 0…N
  3) 若命中呈现 scenario（present）：
       complete(phase=act, intent=present) × 0…1
       无模版则本地透传 work 结论，不请求 Website
  4) 本地固定回复（identity / advice / chat / unknown）→ 可不请求 Website（act 可为 0）；
       若本轮已有 hold（如先 navigate），仍须 settle
  5) 成功 → settle；AgentError → abort（catfood_spent=0）
```

- 自备 Provider：**不传 `ntq` 块**。  
- 链路计数以**用户 prompt** 为边界，不以工具步或 HTTP 连接为边界。

---

## Website 侧职责

1. 校验会员 token、解析 `ntq` 块。  
2. 按 `(phase, intent)` → 内部模型路由表（可配置；App 不感知模型名）。  
3. 有 `turn_id`：**hold** 预扣；settle 写一条会员流水。无 `turn_id`：即时入账（兼容）。  
4. 把 `messages` 转给选定上游；**不要**把 `ntq` 原样转给上游。  
5. 每次补全可写 prompt-track **step**；settle/abort 时按规则写 **主表**（oos/advice/error/heavy 强制；普通按抽样率）。  
6. 响应保持 OpenAI 形；hold 期间回传预览 `catfood_spent`；结算以 settle/abort 为准：

```json
{
  "choices": [...],
  "usage": {...},
  "ntq": {
    "phase": "navigate",
    "intent": null,
    "turn_id": "…",
    "turn_status": "open",
    "catfood_spent": 0.02,
    "balance": 12.3
  }
}
```

---

## 最小路由表（Website 配置示例）

```text
navigate           → deepseek-flash
act + explain*     → glm-4-flash
act + worker       → deepseek-flash
unknown intent     → glm-4-flash
```

模型名、单价、fallback **只在 Drupal**，不进 App。

---

## 非目标

- App 不传具体模型名（调试开关除外，默认关）。  
- 协议不承载本机工具落盘；只承载「这次补全的 phase / intent / turn_id」。  
- 会话记忆以 App 拼进 `messages` 为主；`session_id` 供远端审计/限流。  
- 不把多次「发送」合并成一个账单。
