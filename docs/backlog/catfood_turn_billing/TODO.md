# 猫粮按轮结算 — 已落地（抽样双表）

**状态：** 已实施（官网 `ntq_ai` + App agent）  
**背景：** 会员流水曾按每次 `chat/completions` 记账；现改为一次用户发送 = 一个 `turn_id`，settle 一条总账。

**约定：** 做完删行。有架构结论时补 `ntq_ai` / agent 相关 DEC。

---

## 已拍板（仍有效）

1. **对用户可见：一次提问 / 一轮任务 → 一条总账**；气泡「本次消耗」与该条同数。
2. **对内：** 每次 upstream request 仍保留明细（billing leg + prompt-track step）。
3. **失败任务免费：** 红字失败 → abort，猫粮 0。
4. **月赠周期：** UTC 自然月；本项未改。
5. **抽样双表：** 主表 = 用户 question + 调用次数 + 总 token/猫粮；子表 = 每条调用链。强制：error、heavy（默认 50 万 token，后台「万」可配）、oos、advice。

---

## 实施清单

### 官网 `ntq_ai`

- [x] 协议：补全请求带 `turn_id`（App 每轮生成，整轮复用）
- [x] 预扣 / 明细按 request；**会员流水 SSOT** 仅在 turn **成功结算**时写一条汇总
- [x] turn 失败 / 超时未 settle → 退回该 turn 已扣；不写用户可见消耗行
- [x] `GET usage`：隐藏 hold / usage_refund；有 turn 的 usage 为 settled 汇总；无 turn_id 旧行仍可见
- [x] settle 回包：`catfood_spent` / `tokens` / `request_count`
- [x] `ntq_ai_prompt_track` 主表扩展 + `ntq_ai_prompt_track_step` 子表；settle/abort 抽样；heavy 阈值设置；管理详情

### App

- [x] `Agent.run` / member_channel：整轮共用 `turn_id`；成功 settle / AgentError abort
- [x] 气泡 `catfood_spent` = settle 回包；失败 = 0
- [x] ask / member complete 透传 `ntq.turn_id`

### 文档

- [x] `NTQ_REMOTE_PROTOCOL`：turn 结算与「失败免费」
- [ ] 月赠：对外说明自然月（若产品文案缺）— 仍挂别处

---

## 明确不做

- 注册周年 / 滚动 30 天月赠
- 把 request 明细继续当默认用户流水
- 失败轮仍按已产生 request 向用户收费
- 跨多次「发送」合并账单
- 把 upstream 厂商模型名暴露给会员 UI

---

## 后续：省猫粮（工具面）— 未做

**动机：** 工具名进 system prompt，清单越长越费 token/猫粮。  
**时机：** 放在「怎么省猫粮」专项里做，**不挡** explain 找答案收尾。  
**现状（2026-12-10）：** 已实现公开工具约 **55**（自 ~108 收拢）。

- [x] **合并 explain 只读族（优先）**
  - `list_module_docs` / `search_module_docs` / `read_module_doc` → 单一 `module_docs`（`action=list|search|read`）
  - `search_core_code` / `read_core_code` → 单一 `core_code`（`action=search|read`）
  - 同步 catalog / runner / `WIKI_READ_TOOLS` / wiki 路径表 / `at` paths / 测试；**无兼容旧工具名**（0.x）
- [x] **清已合并旧名 + strategy 写作域**
  - 删 `start_*` 细作业 / `read_*_report` 细报告 / `search_wiki` / `lookup_framework_index` → `start_strategy_job` / `read_report` / `search_knowledge`
  - `create/write/validate/enable/patch/rolling` → `strategy_ops(action=…)`
- [x] 瘦 explain 白名单：移出 `list_indicators` / `list_stock_pool_*` / `preview_stock_filter` / `list_strategy_entities` / `check_data_freshness` / `list_data_contract_keys` / `list_custom_modules`（仅留 work）；`WIKI_READ_TOOLS` ≈18
- [x] work 面 tag 同构：`tag_ops(action=create|write|validate|enable|start)`
- [x] work 面 data_ext 核心：`data_ext_ops(resource=table|data_source|data_contract, action=…)`
- [x] `series_ops` / `post_process_ops` 写作同构
- [x] `module_docs` / `core_code` 并进 `list_dir` / `search_files` / `read_file` 的 `root=module_doc|core` 分支

