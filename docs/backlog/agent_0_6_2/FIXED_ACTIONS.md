# 固定文案 action：identity / feedback / confirm

**状态（2026-12-08）** · 总表 [INDEX.md](./INDEX.md)

| action | 状态 | 说明 |
|--------|------|------|
| `identity` | **已收口** | 固定 `whoiam` intro；正则/分类器可触发；不调模型 |
| `feedback` | **已收口** | 尽量 `Feedback.submit`；失败用 `feedback_kept`；不调模型 |
| `confirm` | **暂缓** | 缺槽中间态，用户难「直接触发」；与 worker 计划确认不是同一层。分类器暂勿标 confirm |

## confirm 以后怎么定（待拍板）

可选方向（未选）：

1. **保留粗 action**：仅「意图清楚但缺关键槽」→ 固定补全句  
2. **并入 work/explain**：缺槽由执行器 reply 追问，Nav 不再出 confirm  
3. **删除粗 action**：队列里不再出现（0.x 可直接删，无兼容垫片）

未定前：缺槽 → work/explain；语意不明 → out_of_scope。

## 与 work 计划确认的区别

- Nav `confirm`：分流阶段「话没说全」  
- Worker `plan_confirm` / `blocked_confirm`：执行中「计划要不要跑」  
