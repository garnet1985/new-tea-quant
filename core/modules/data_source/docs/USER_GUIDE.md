# Data Source — 用户指南

**模块：** `modules.data_source` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

`DataSource 对接外部数据源（Tushare、Yahoo 等），把数据拉下来存进本地数据库。`
相关：[README.md](../README.md) · [API.md](../API.md) · [ARCHITECTURE.md](./ARCHITECTURE.md)

---

## 功能总览

- 一键从外部数据源（默认 Tushare）抓全量历史：股票列表、K 线、行业、指数、宏观
- 每日增量更新：只抓"上次抓到之后"的新数据，不重复拉历史
- 限流和重试内置：按各 Provider 的限速自动排队，失败的任务下次接着补
- 抓取状态落盘：每次运行写一份 `status.json`，UI 任务栏直接看进度
- 想接新数据源（Wind、东财等）只需新增 Provider 和 Handler，不动主流程

## 配置说明

| 配项 | 在哪配 | 默认值 | 说明 |
|------|--------|--------|------|
| Tushare token | `userspace/modules/ntq_external/data_source/providers/tushare/auth_token.txt`，或环境变量 `TUSHARE_TOKEN` | 无 | 必填。token 从 [tushare.pro](https://tushare.pro) 个人页拿 |
| 各数据源的启用开关、目标表 | `userspace/modules/ntq_external/data_source/handlers/<name>/settings.py` 里的 `settings` | 全部已启用 | 关掉某个数据源就把对应 entry 禁用 |
| 数据源列表（哪些 key 存在） | `userspace/modules/ntq_external/data_source/mapping.py` 的 `DATA_SOURCES` | 系统默认 | 一般不用动；新增数据源时登记 |
| 抓取样本股票池 | `data.json` 的 `use_sample_stock_list` | `null` | 设为整数则只抓 / 只保留这么多只样本股，开发期省时间 |

## 两套 userspace 包（勿混用）

| 包 | 用途 | SSOT |
|----|------|------|
| **官网续传（本机默认）** | `provider_name: ntq` + 空壳 `*Hooks`；从官网同步已入库数据 | `new-tea-quant/userspace/modules/ntq_external/data_source/` |
| **中转站 crawl** | Tushare/AKShare 抓取写入同名表；复杂 `*Handler` | Drupal `ntq_data/crawl_handlers.zip` → 一键部署覆盖 mapping + handlers |

开发机**不要**对默认 userspace 点「一键部署 handlers」，除非在做中转站联调——部署会用 crawl mapping **覆盖**官网续传配置。`providers/`（含 Tushare token）不在 zip 内，部署后仍保留。

## 常见使用方式

### 场景 1：本机首次续传（官网 ntq）

1. 确认 `mapping.py` 仍是官网续传包（handler 名为 `*Hooks`，settings 里多为 `provider_name: ntq`）。
2. 配好会员 / 官网通道后跑 `python cli.py renew`（不传参数 = 全部已启用源）。
3. 状态写到 `status.json`；完成后 `python cli.py list tables` 确认表都在。

### 场景 2：中转站首次抓取（Tushare）

1. 在服务器 NTQ 后台 **NTQ data → Settings → 一键部署 handlers**，或手动解压 `crawl_handlers.zip` 覆盖 `mapping.py` + `handlers/`。
2. 写 `userspace/modules/ntq_external/data_source/providers/tushare/auth_token.txt`（或 `TUSHARE_TOKEN`）。
3. 跑 `python cli.py renew`。限流见 `providers/tushare` 的 `api_limits`。

### 场景 3：每日增量更新

1. 直接跑 `python cli.py renew`。
2. 系统比对本地最新与真实世界最近交易日，只抓增量。
3. 失败任务下次 renew 接着补；强制全量：`python cli.py renew <表名或 key> --force`。

### 场景 4：只更新某一张表

1. `python cli.py renew list --json` 看可选目标。
2. 例如 `python cli.py renew sys_data_stock_klines`。

### 场景 5：清理运行日志

1. `python cli.py renew --clear-logs`（已结束的运行目录会删，进行中的保留）。

### 场景 6：接一个新的数据源

1. 在 `userspace/modules/ntq_external/data_source/providers/` 下加 Provider（继承 `BaseProvider`）。
2. 在 `userspace/modules/ntq_external/data_source/handlers/<name>/` 下加 **`DataSourceHooks` 子类** + `settings.py`（勿再子类化引擎内部的 `BaseHandler`）。
3. 在 `userspace/modules/ntq_external/data_source/mapping.py` 的 `DATA_SOURCES` 登记一行。
4. 重启后 `renew <新 key>`。

## 常见坑与注意事项

- **本机被 crawl zip 覆盖后「续传」变抓取：** mapping 会变成 Tushare `*Handler`；从 git 恢复 `userspace/modules/ntq_external/data_source` 或改回官网包。
- **中转站没配 token：** 所有 Tushare 任务报未授权。写 `auth_token.txt` 或 `TUSHARE_TOKEN`。
- **Tushare 积分不够：** 高积分接口会 401；升级积分或在 mapping / settings 关掉对应源。
- **限流卡住：** 单 token 约 500 次/分钟，超限会等窗口；勿连按 Ctrl+C 丢进度。
- **进程被杀：** 已写入数据保留，下次从本地最新日期续抓。
- **`renew --force` 慎用：** 从默认起点重拉，全市场可能要数小时。

## 相关文档

- [概览 README](../README.md)
- [公开 API](../API.md)
- [架构](./ARCHITECTURE.md)
- [术语表](../glossary.yaml)
- [快速上手](../QUICKSTART.md)
