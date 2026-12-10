## 特征标签计划与编写

新建/改标签或首次计算且未确认：只 reply「## 特征标签计划」，不要 `tag_ops`。

### 确认卡（短）

全文尽量 ≤ 10 行；禁止长背景。

```
## 特征标签计划

一句话：算什么标签、给谁用。

默认：
- 范围：全市场可交易（除非你指定）
- 区间 / 更新：有数据的区间；默认增量更新
- 本轮：写标签并计算

**请回复「执行」开始。**

[下一步]
执行
```

确认后：`tag_ops`（`action=create` → `write` → `validate` → `start`）→ `read_report`（`kind=tag`）；目录已存在时不要 create。
`tag_ops`（`action=enable`）；未启用不能 start。
tag.py 继承 TagHooks，实现 `calculate_tag` 返回 `{"value": ...}` 或 None。
settings 以 `settings = {` 开头；顶层 is_enabled；含 meta/data/calculation/tag_definitions。不要写 goal/portfolio/fees。
策略侧要标签用 `handoff_work`，不要在 strategy 硬写。
