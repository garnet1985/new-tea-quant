# Agent 实时数据方向

**状态：** 分流已锁定；**RT.1–RT.4 首版已落地**（`get_spot_quote` + oos→guide）；RT.5–RT.7 / Tushare 真接口可继续  
**相关：** CHANGELOG 0.6.2；[`BOUNDARY_LOCAL_REMOTE.md`](./BOUNDARY_LOCAL_REMOTE.md)；[`NAVIGATOR_INTENTS.md`](./NAVIGATOR_INTENTS.md)；data_source（AKShare / Tushare）；`web_search` / knowledge_brief  
**产品一句话：** 问「现在价 / 今天盘面 / 新闻」→ **分流后按工具优先级取数**；标明来源与时间；**不是**行情终端，**不是**荐股。

**本阶段：** 语言/语气靠后；本话题以**意图分流 + 工具降级链**为主。

---

## 1. 先分流，再选工具（已锁定）

用户话先拆成意图，**不要**一套工具打天下：

| 意图 | 典型话 | Navigator | 主工具链 |
|------|--------|-----------|----------|
| **Q 报价 / 当日盘面事实** | 现在多少钱、今天涨跌、盘中价 | **可执行**（guide 调只读工具，或轻 worker）— **不再** `out_of_scope` | 结构化行情 provider → 失败再搜网辅证 |
| **N 新闻 / 资讯背景** | 今天出了什么、某某新闻、宏观热点 | **guide**（已有） | `web_search` / 官网 knowledge_brief（DS 网页能力） |
| **H 历史（昨日起）** | 去年走势、某日收盘、和昨天比里的「昨天」 | guide / worker | **本机历史库**（`preview_data_rows` 等）；不用实时源冒充 |
| **X 跨「今天+更早」** | 最近一周含今天 | guide | **双源**：昨日起历史 + 今天实时；回复分述来源 |
| **A 荐股外壳** | 现在能买吗、推荐一只 | **advice** | 拒→引导；**不**拿实时价当买卖建议 |

日历（是否开市）继续 `trading_calendar`，与报价工具分开。

---

## 2. 当天 vs 更早（已锁定）

| 时间范围 | 性质 | 来源 |
|----------|------|------|
| **当天（到现在）** | 实时 / 准实时 | 下表「报价链」 |
| **昨天或更早** | 历史 | 本机已入库数据 |
| **跨日** | 双源 | 分述，禁止混成同一库 |

实时失败：**降级或诚实不可用**；禁止用过期日线假装「现在价」。

---

## 3. 工具优先级（已锁定）

### 3.1 报价 / 当日盘面（Q）

数字优先走**结构化**源；搜网只作缺口/核对，并标明「网页摘录，可能有延迟」。

```text
1. 本机 data_source 实时能力（有则用，如 AKShare 类）
2. Tushare 等需凭证 provider（有 token 再用）
3. 官网相关 API（若产品已暴露行情/简报接口）
4. DeepSeek / 会员 web 能力：knowledge_brief 或 web_search（最后）
```

任一步成功 → 回答 + **来源 + 时间戳/延时说明**。  
全失败 → 说明不可用，可引导看本机历史或改问新闻背景。

### 3.2 新闻 / 资讯（N）

```text
1. 会员：远端 knowledge_brief（官网通道）
2. 否则：本机 DeepSeek 等 web_search（有 Key）
3. 用户贴了链接 → read_url
```

禁止把搜网结果写成「精确成交价」而不加标注。

### 3.3 历史（H）

本机库优先；与实时链隔离。

---

## 4. 与 Navigator / 边界

| 现状 | 目标 |
|------|------|
| 「现在股价」→ `out_of_scope` 固定拒 | 有工具则 **guide（或 quote 意图）走工具链** |
| 新闻 → guide + web_search | **保持** |
| 荐股 → advice | **保持**；实时价只作事实，不升维 |

接入后：

- classifier / regex：报价类从 oos 挪到可执行  
- guider/worker：允许调报价工具；redlines 仍禁荐  
- 实时结果**短命**：可进 Task facts（带时间），不进 Global 长期记忆  

Reply pattern 影子：`[fact_from_tool] → [source_note] → [next?]`；勿升维成 advice。

---

## 5. 非目标

- Level-2 / 全市场推送终端  
- 用实时价改写回测历史库  
- 无来源的「拍脑袋现价」  
- 首期做成多市场完备（默认 A 股即可，美股等后扩）

---

## 6. 实现 Todo（直接）

| ID | 项 | 状态 |
|----|-----|------|
| RT.1 | Agent 报价工具：`get_spot_quote`；AKShare `get_spot_quote` | ✅ |
| RT.2 | §3.1 降级链 AKShare → Tushare（有方法）→ 失败 hint | ✅ 首版 |
| RT.3 | Navigator：报价 → guide；金标/regex 已改 | ✅ |
| RT.4 | guider/worker/responsibility 文案已改 | ✅ |
| RT.5 | 新闻路径确认 brief/web_search 优先级 | 已有；可再补例句 |
| RT.6 | 双源跨日：回答模板必须分述 | 待做 |
| RT.7 | 与 advice 金标：有价仍不荐股 | 文案已禁升维；金标可加一条 |

细节字段名 / 官网 API 路径 → 实现时对 `data_source` 与 ntq_ai 再对表。

---

## 7. 修订

| 日期 | 说明 |
|------|------|
| 2026-12-06 | 方向：当日实时多源；昨日起历史；跨日双源分述 |
| 2026-12-07 | 锁定：意图分流 Q/N/H/X/A；工具优先级链；oos→可执行；实现 todo RT.* |
| 2026-12-07 | 落地 get_spot_quote + Navigator guide；Tushare 方法位预留 |
