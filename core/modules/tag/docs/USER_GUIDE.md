# Tag — 用户指南

**模块：** `modules.tag` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

`Tag 批量算因子并存到数据库——每日全市场跑一遍 PE、PB、换手率，策略回测时直接查表用。`  
相关：[README.md](../README.md) · [API.md](../API.md) · [ARCHITECTURE.md](./ARCHITECTURE.md)

---

## 功能总览

- 自动发现 `userspace/tags/` 下的因子场景，列出可以跑哪些
- 跑"打标"：把一只股 / 一个时点的因子值算出来，落进数据库
- 支持增量续算——从每只股上次算到的日期往后接着跑，不用每次从头算
- 支持三种计算方式：按股票逐只算（如 PE、换手率）、按整个市场算（如宏观口径）、非时序一次性批量算（如地域归类）
- 策略只要在 `settings.py` 里声明引用，就能直接查到这些因子值，不用自己再算一遍

## 配置说明

因子场景的用户可配项都在 `userspace/tags/<你的场景>/settings.py`。下面是最常调的几组字段（全字段说明见 `userspace/tags/settings_example.py`）：

| 配项 | 在哪配 | 默认值 | 说明 |
|------|--------|--------|------|
| `is_enabled` | settings.py 根级 | `False` | 是否被框架发现；忘了开 CLI 列表里看不到 |
| `meta.key` | settings.py `meta` | 必填 | CLI `--scenario` 用的短名，全局唯一 |
| `core` | settings.py `core` | `{}` | 场景私有参数（阈值、映射表等），键名自定 |
| `calculation.update_mode` | settings.py `calculation` | `incremental` | `incremental`=从上次进度续算；`refresh`=指定区间重算 |
| `calculation.recompute` | settings.py `calculation` | `False` | 一次性运维开关，本次跑等价 refresh |
| `calculation.is_dry_run` | settings.py `calculation` | `False` | 只算不落库，试算用 |
| `calculation.execution.start_date` / `end_date` | settings.py `calculation.execution` | 空=全量范围 | 计算区间（YYYYMMDD） |
| `calculation.execution.mode` | settings.py `calculation.execution` | `entity_based` | 仅"按股票逐只算"场景生效；`entity_based` 或 `slice_based` |
| `data.base.data_key` | settings.py `data.base` | 必填 | 主数据（日 K / 周 K / 宏观 / 股票列表），决定走哪种计算方式 |
| `data.required` | settings.py `data` | `[]` | 额外要注入的数据（板块指标、其它宏观等） |
| `data.min_required_records` | settings.py `data` | `0` | 触发因子前至少需要多少根历史记录（warmup） |
| `tag_definitions` | settings.py 根级 | 必填 | 列出本场景会打上哪些标签，至少 1 条 |

## 常见使用方式

### 场景 1：每日定时刷新一批因子

1. 先拉数据：`python cli.py r`，把 K 线、财报等更到最新。
2. 跑所有启用的场景：`python cli.py t`；只想跑某一个就加 `--scenario 短名`。
3. 默认走 `incremental`，从每只股上次算到的日期往后接着算，已算过的部分不重跑。
4. 想每天定时刷一次，把这条命令挂到系统计划任务（cron / 任务计划程序）里即可。

### 场景 2：在策略里引用一个因子

1. 打开策略的 `settings.py`。
2. 在 `data.required` 里加一条：`{"data_key": "tag", "params": {"tag_scenario": "场景短名"}}`。
3. 策略代码里跟读普通字段一样取因子值（来自当日注入的记录）。
4. 前提是这个因子已经跑过、库里有值——否则会读到空。

### 场景 3：手动重算某段时间的因子

1. 打开场景的 `settings.py`。
2. 把 `calculation.execution.start_date` / `end_date` 设成想重算的区间。
3. 把 `calculation.update_mode` 改成 `refresh`（或者临时把 `recompute` 设为 `True`）。
4. 跑 `python cli.py t --scenario 场景短名`。
5. 跑完记得把 `recompute` 改回 `False`、把区间恢复，避免下次又重算。

### 场景 4：先试算看看，不落库

1. 把 `calculation.is_dry_run` 设为 `True`。
2. 跑 `python cli.py t --scenario 场景短名`。
3. 终端会打印将要打上的标签和值，但不写数据库、也不推进进度水位。
4. 验证逻辑没问题后关掉 dry_run 再真跑一遍。

## 常见坑与注意事项

- **改了因子代码，策略里读到的还是旧值：** Tag 默认走 `incremental`，只续算新数据，不会回头重算历史。改了 `tag.py` 的计算逻辑后，要用 `refresh`（或 `recompute: True`）把目标区间重算一遍。
- **算出来全是空 / NaN：** 最常见是底层数据还没抓到对应区间，先跑 `python cli.py r` 更新；其次检查 `data.min_required_records` 是不是太小（warmup 不足也算不出有效值）。
- **CLI 找不到场景：** 用 `python cli.py ls tags` 看实际被发现的场景和短名；依次检查 `is_enabled: True`、目录不在 `_` 开头路径下、`meta.key` 全局唯一。
- **"按股票逐只算"场景忘了写 `execution.mode`：** 这类场景需要显式声明 `entity_based` 或 `slice_based`；横截面逻辑必须在 `slice_based` 下才能跑通。
- **value 里塞了分类信息：** 一个标签的 value 只放"当时的注解"（数量、明细），分类名写在 `tag_definitions` 的 `display_name` 里，别塞进 value。

## 相关文档

- [概览 README](../README.md)
- [公开 API](../API.md)
- [架构](./ARCHITECTURE.md)
- [术语表](../glossary.yaml)
- [快速上手](../QUICKSTART.md)

---

## 创建标签场景（模板与钩子）

> 原 ntq_knowledge know_how / wiki 用法并入；助手请以本 USER_GUIDE 为准。

## 从模板创建

```bash
python cli.py t -n my_tag
```

会在 `userspace/tags/my_tag/` 下生成 `settings.py` 和 `tag.py`。

## 两个文件

| 文件            | 职责                                    |
| ------------- | ------------------------------------- |
| `settings.py` | 标签配置（数据源、计算模式、定义列表）                   |
| `tag.py`      | 标签钩子，继承 `TagHooks`，实现 `calculate_tag` |

## settings.py

```python
settings = {
    "is_enabled": True,
    "meta": {
        "key": "market_cap_tier",
        "display_name": "市值等级",
        "description": "按总市值分为大/中/小盘",
    },
    "data": {
        "base": {"data_key": "stock.kline.daily"},
        "required": [],
        "min_required_records": 1,
    },
    "calculation": {
        "execution": {"mode": "entity_based"},
        "start_date": "2020-01-01",
        "end_date": "2024-12-31",
        "update_mode": "incremental",
    },
    "tag_definitions": [
        {"name": "large_cap", "display_name": "大盘", "description": "市值>500亿"},
        {"name": "mid_cap", "display_name": "中盘", "description": "市值100-500亿"},
        {"name": "small_cap", "display_name": "小盘", "description": "市值<100亿"},
    ],
}
```

### 关键字段

| 字段                           | 说明                                               |
| ---------------------------- | ------------------------------------------------ |
| `meta.key`                   | 标签唯一标识                                           |
| `data.base.data_key`         | 决定路由模式（per\_entity / global / non\_time\_series） |
| `calculation.execution.mode` | `entity_based` 或 `slice_based`（仅 per\_entity 需要） |
| `calculation.update_mode`    | `incremental` / `refresh`                        |
| `calculation.recompute`      | True = 全量重建                                      |
| `tag_definitions`            | 标签定义列表                                           |

### data.base 路由

| data.base 特征               | 路由             | 说明                         |
| -------------------------- | -------------- | -------------------------- |
| per\_entity + time\_series | BacktestEngine | 逐股逐日计算                     |
| global + time\_series      | 主进程            | 全局单份，sentinel `__global__` |
| non\_time\_series          | 主进程一次性         | 不按时间遍历                     |

## tag.py

```python
from core.modules.tag.contracts import TagContext, TagHooks


class MarketCapTagHooks(TagHooks):
    def calculate_tag(self, ctx: TagContext) -> dict | None:
        klines = ctx.data.items.get(ctx.base_data_key, [])
        if not klines:
            return None

        last_bar = klines[-1]
        market_cap = last_bar.get("total_market_cap")

        if market_cap is None or ctx.data.tag_definition is None:
            return None

        if market_cap > 500e8:
            active = "large_cap"
        elif market_cap > 100e8:
            active = "mid_cap"
        else:
            active = "small_cap"

        # 特性是标签本身。只给当前命中的定义写值，value 是当时的注解。
        if ctx.data.tag_definition.name != active:
            return None
        state_key = f"last_tag:{ctx.data.entity_id}"
        if ctx.custom.get(state_key) == active:
            return None
        ctx.custom[state_key] = active
        return {"value": f"{market_cap / 1e8:.1f}亿元"}
```

### calculate\_tag 返回值

| 返回                                                   | 说明      |
| ---------------------------------------------------- | ------- |
| `{"value": ..., "start_date": ..., "end_date": ...}` | 给当前标签写上当时的注解 |
| `None`                                               | 跳过，不写入  |

`value` 可以是字符串、数字、字典、列表——存为 JSON。它是注解，不是分类。高市值 / 中市值 / 低市值这种特性写在 `tag_definitions`，界面上的名字用 `display_name`。互斥特性只在 `definition.name` 等于当前命中的标签时返回，并用 `ctx.custom` 记住上一个标签，避免把分类塞进 `value`。

### ctx.data 常用字段

| 字段                        | 说明                |
| ------------------------- | ----------------- |
| `ctx.data.now`            | 当前日期              |
| `ctx.data.entity_id`      | 当前实体 ID           |
| `ctx.data.items`          | 按 data\_key 分组的数据 |
| `ctx.data.tag_definition` | 当前标签定义            |
| `ctx.data.prior_value`    | 上次计算的值（增量热启动）     |

## non\_time\_series 标签示例

对于不按时间遍历的标签（如经济区归类），`data.base` 用 `stock.list`：

```python
settings = {
    "data": {
        "base": {"data_key": "stock.list"},
        "min_required_records": 0,
    },
    "calculation": {
        "update_mode": "refresh",
        "recompute": True,
    },
    "tag_definitions": [
        {
            "name": "yangtze",
            "display_name": "长三角",
            "description": "上海、江苏、浙江、安徽",
        },
        {"name": "pearl", "display_name": "珠三角", "description": "广东、深圳"},
        {"name": "other", "display_name": "其它", "description": "未命中"},
    ],
}
```

框架对每个 `tag_definition` 调用一次 `calculate_tag`。经济区本身是标签；当前定义命中时，`value` 写该区的注解（只数、地区），其它定义返回 `None`。完整例子见 `userspace/tags/demo/stock_area_cluster/`。

## 运行标签

```bash
# 运行所有已启用标签
python cli.py t

# 运行指定标签
python cli.py t --scenario market_cap_tier

# 试运行（不落库）
python cli.py t --dry-run

# 只跑前 N 个实体（试验用）
python cli.py t --entity-limit 5

# 列出已发现的标签
python cli.py t --list
```

## Python API

```python
from core.modules.tag import Tag

tag = Tag()
tag.refresh()
tag.execute(scenario_name="market_cap_tier")
```

## 数据库表

标签计算结果写入：

| 表                       | 内容                                                              |
| ----------------------- | --------------------------------------------------------------- |
| `sys_data_tag_scenario`      | 场景元数据                                                           |
| `sys_data_tag_definition`    | 标签定义                                                            |
| `sys_data_tag_value`         | 标签值（entity\_id, tag\_definition\_id, as\_of\_date, json\_value） |
| `sys_meta_tag_calc_progress` | 增量计算水位线                                                         |

## 策略中使用标签

在策略 settings.py 的 `data.required` 中声明：

```python
"data": {
    "required": [
        {"data_key": "tag", "params": {"tag_scenario": "market_cap_tier"}},
    ],
}
```

策略钩子中通过 `ctx.data.items_with_meta().get("tag")` 读取标签数据。
