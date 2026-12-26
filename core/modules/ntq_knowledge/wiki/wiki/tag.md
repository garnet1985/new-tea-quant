---
title: 标签系统
aliases:
  - tag
  - labeling
  - 标签
  - 打标签
  - 因子
  - 标签系统
  - Tag 标签系统
summary: 标签系统把每天的因子算好存进库。策略声明引用之后直接读，不用自己再算一遍。改了算法要按区间重算。
---

# 标签

标签先把一类判断算好，例如市值档、利率环境、经济区。算完的结果进库，策略回测时直接读。同一个判断只算一次，好几个策略都能用。

场景放在 `userspace/extension/tags/<名字>/`。每个场景有 `settings.py` 和 `tag.py`。怎么新建见 [创建标签](./create_tag.md)。

## 每天怎么跑

先把行情更到最新：`python cli.py r`。再跑已经打开的场景：

```bash
python cli.py t
```

只跑一个，加上 `--scenario`，名字用场景的 `meta.key`，或目录路径，例如 `demo/market_cap_tier`。看现在有哪些：`python cli.py ls tags`，或 `python cli.py t --list`。

默认从每只股票上次算到的日期往后接着算，已经算过的不重做。想每天固定跑，把 `python cli.py t` 挂到系统的定时任务里即可。

想先试、不写库：`python cli.py t --scenario 场景名 --dry-run`。终端会打出将要写入的值，进度也不会往前推。只跑前几只股票做试验：加上 `--entity-limit 5`。

## 策略里怎么用

先确认这个标签已经跑过、库里有值。然后在策略的 `settings.py` 里声明：

```python
"data": {
    "required": [
        {"data_key": "tag", "params": {"tag_scenario": "market_cap_tier"}},
    ],
}
```

钩子里用 `records.series("tag")` 读到今天为止的标签行。市值档这类标签往往只在档位变化那天写入，所以要看「截至今天最近一条」，不要只看今天有没有新行。可跑的例子：`userspace/strategies/demo/near_low_cap_tagged/`。

库里没有这个场景的值时，读到的是空。先跑标签，再跑策略。

## 重算一段历史

改了 `tag.py` 的算法之后，旧结果不会自动回头重算。把 `calculation.update_mode` 改成 `refresh`，或临时把 `calculation.recompute` 设成 `True`，并写好 `calculation.execution.start_date` 和 `end_date`，再跑一次。跑完把 `recompute` 改回 `False`，避免下次又整段重来。

`refresh` 会按这段区间重算。`recompute` 是一次性的运维开关，这一次相当于重算，还可能重建场景自己的登记。

## 设置里常改的几项

都在场景的 `settings.py`。更全的注释在 `userspace/extension/tags/settings_example.py`。

| 配什么 | 在哪 | 说明 |
| --- | --- | --- |
| `is_enabled` | 最外层 | 关掉的场景，列表里看不到，也不会被默认跑到 |
| `meta.key` | `meta` | 短名，全局不能重复。命令行用它找场景 |
| `core` | `core` | 这个场景自己的阈值。钩子里读 `ctx.settings.core` |
| `data.base.data_key` | `data.base` | 主数据。日 K、宏观、股票列表走的算法不一样，见 [创建标签](./create_tag.md) |
| `data.required` | `data` | 主数据之外还要带上的数据，例如另一路宏观 |
| `data.min_required_records` | `data` | 开始算之前至少要有多少条历史 |
| `calculation.update_mode` | `calculation` | `incremental` 接着上次算；`refresh` 按区间重算 |
| `calculation.execution.mode` | `calculation.execution` | 只有按股票逐只算的场景需要：`entity_based` 或 `slice_based` |
| `tag_definitions` | 最外层 | 这个场景会打上哪些标签，至少一条 |

日期写成 `YYYYMMDD`。留空时，开始日用数据设置里的默认起点，结束日用最近一个已经走完的交易日。

按股票算的并发在 `userspace/system/config/worker/worker.json` 的 `job_pipeline.tag`。不要写进场景的 `settings.py`。

## 常见问题

- **改了算法，策略读到的还是旧值。** 默认只续算新日期。要用上面的重算，把目标区间再跑一遍。
- **算出来全是空。** 先更新行情。再看 `min_required_records` 是不是比现有历史还大。按股票算、还要横截面比较时，必须用 `slice_based`。
- **命令行找不到场景。** 先 `python cli.py ls tags`。再查 `is_enabled` 是不是 `True`，目录是不是以 `_` 开头，`meta.key` 有没有和别人重复。
- **列表场景里写了 `execution.mode`，终端出了警告。** 宏观列表这类场景不按股票并行，这个字段会被忽略，算法仍按主数据来。
- **开发时只剩一小批股票。** `data.json` 里的 `use_sample_stock_list` 会限制股票池。它不影响记成 `__global__` 的宏观和列表场景。跑全市场前把它清空。
- **标签写得太多。** 一类特征拆成几个标签，只给当前命中的那一个返回值。分类名写在 `tag_definitions` 的显示名里，`value` 只放当时的说明，例如当时的市值。
