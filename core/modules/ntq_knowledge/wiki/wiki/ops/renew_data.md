---
title: 怎么更新行情
aliases:
  - 更新数据
  - renew
  - 续传
  - 抓取
summary: 本机默认从官网同步已经整理好的行情。用 python cli.py r。不要把中转站的抓取包盖到这份配置上。
---

# 怎么更新行情

本机装好之后，行情是从官网同步下来的，不是自己去爬数据网站。在项目根执行：

```bash
python cli.py r
```

不写后面的名字，就是更新所有已经打开的数据。只更新一项时，在后面加上那一项的名字。想看有哪些，执行 `python cli.py r list`。

平时只补上次之后的新数据。加上 `-f` 会从起点重拉，全市场可能要很久。中途停掉的话，已经写进库的还在，下次会从本地最新的日期接着补。

清掉已经结束的运行记录：`python cli.py r --clear-logs`。正在跑的那一次会留下。

更新进度写在本机。界面上的任务栏读的是这份进度。也可以执行 `python cli.py r list --json` 看各项状态。

本机不要去部署中转站那份抓取包。那会写进 `userspace/extension/data_source/`，同名数据源会改成自己去爬，之后「更新」就不再是同步官网。只有专门做抓取的机器才走那条。

抓取机要自己准备数据网站的令牌：写在 `core/modules/ntq_external/core/data_source/providers/tushare/auth_token.txt`，或设环境变量 `TUSHARE_TOKEN`。没配时，抓取会报没有授权。积分不够时，高积分的接口会失败，需要升级积分，或在配置里关掉对应的那一项。抓取有次数上限，超了会等到下一个时间窗口，不要连续中断。某一项失败了，下次更新会接着补。

盖错了，删掉 `userspace/extension/data_source` 里这份抓取登记和处理目录。官网续传仍在 `core/modules/ntq_external/core/data_source`，处理类名字以 `Hooks` 结尾，设置里的来源是 `ntq`。令牌文件不在抓取包里。

要接一个新的数据来源，放在 `userspace/extension/data_source/`，或已启用自定义模块的 `core/data_source/`：提供方、处理目录，以及 `mapping.py` 里登记的一行。改完重新打开，再更新这一项。日常只同步官网数据的人，不用改这些文件。

开发时如果 `data.json` 把股票池缩成一小批，更新也只处理这一批。要拉全市场，先把这项清空。
