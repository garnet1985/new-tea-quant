---
title: 创建标签
aliases:
  - 创建标签
  - create tag
  - 打标签
  - tag 场景
  - tag.py
summary: 用命令从模板新建标签场景，改设置和计算函数，再跑一次。主数据决定是按股票算、按全市场算，还是只算一次。
---

# 创建标签

一个标签场景是一个目录，里面有两个文件：`settings.py` 管数据和要打哪些标签，`tag.py` 写怎么算。

## 从模板新建

```bash
python cli.py t -n my_tag
```

会在 `userspace/extension/tags/my_tag/` 生成这两个文件。把 `is_enabled` 设成 `True`，把 `meta.key` 改成和你想用的短名一致。

## 主数据决定怎么算

不要自己再写一套分类字段。框架看 `data.base.data_key`：

| 主数据 | 怎么算 | 要不要写 `execution.mode` |
| --- | --- | --- |
| `stock.kline.daily`、`index.kline.daily` 这类按只股票的行情 | 每只股票按自己的日期往前算 | 要写。各算各的用 `entity_based`；同一天要看全市场再用 `slice_based` |
| `macro.gdp`、`macro.lpr` 这类全市场共用的序列 | 主进程按交易日往前推，结果记在 `__global__` | 可以不写。写了会警告，然后忽略 |
| `stock.list`、`index.list` 这类名单 | 主进程算一次，不按天循环 | 可以不写。写了会警告，然后忽略 |

按股票算时，股票池来自主数据对应的名单。还可以写 `to_entity_list`，在开跑前筛一次。宏观和名单场景不会加载「按股票」的附加数据。

## 按股票算的最小例子

```python
settings = {
    "is_enabled": True,
    "meta": {
        "key": "my_tag",
        "display_name": "我的标签",
    },
    "core": {},
    "calculation": {
        "update_mode": "incremental",
        "execution": {"mode": "entity_based", "start_date": "", "end_date": ""},
    },
    "data": {
        "base": {"data_key": "stock.kline.daily", "params": {}},
        "required": [],
        "min_required_records": 0,
    },
    "tag_definitions": [
        {"name": "my_tag", "display_name": "我的标签"},
    ],
}
```

```python
from typing import Any, Dict, Optional

from core.modules.tag.contracts import TagContext, TagHooks


class MyTagHooks(TagHooks):
    def calculate_tag(self, ctx: TagContext) -> Optional[Dict[str, Any]]:
        rows = ctx.data.items.get("stock.kline.daily") or []
        if not rows:
            return None
        latest = rows[-1]
        return {"value": {"as_of_date": ctx.data.now, "close": latest.get("close")}}
```

## 钩子里能读什么

`calculate_tag` 对每个标签定义各调用一次。返回 `{"value": ...}` 就写入；返回 `None` 就跳过，这一天不写。`value` 可以是文字、数字、字典或列表。它是当时的说明，不是分类名。分类写在 `tag_definitions`，界面上显示 `display_name`。

常用的是：

- `ctx.data.now`：这一天
- `ctx.data.entity_id`：当前股票。宏观和名单场景是 `__global__`
- `ctx.data.items`：按数据名分开的历史。取数用的名字要和设置里声明的一致
- `ctx.data.tag_definition`：这一次正在算的那个标签
- `ctx.data.prior_value`：这个标签上次写下的值
- `ctx.settings.core`：设置里的阈值
- `ctx.custom`：这一轮计算里自己记住的状态。多只股票时，键里带上股票代码

几个标签互斥时，只在当前定义等于命中的那个时返回，并用 `ctx.custom` 记住上一档，避免每天都写同一档。完整例子：`userspace/extension/tags/demo/market_cap_tier/`。

## 宏观和名单

宏观场景把主数据换成 `macro.lpr` 这类名字。需要第二路宏观时，放进 `data.required`。例子：`userspace/extension/tags/demo/macro_rate_stance/`。

不按时间推进的归类，主数据用 `stock.list`。框架对每个标签定义调用一次。经济区本身是标签名，`value` 写该区当时的只数和地区。例子：`userspace/extension/tags/demo/stock_area_cluster/`。这类场景常用 `update_mode: refresh`。

## 跑起来

```bash
python cli.py t --scenario my_tag
```

场景没被执行时，依次看：开关是否打开、`--scenario` 是否为 `meta.key` 或目录路径、目录里是否同时有 `settings.py` 和 `tag.py`。

钩子里读不到数据时，核对 `data.base` 和 `data.required` 的名字，以及代码里取的是不是同一个名字。取数之后怎么跑、怎么给策略用，见 [标签](./tag.md)。
