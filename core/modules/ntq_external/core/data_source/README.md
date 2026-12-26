# 数据源（`core/modules/ntq_external/core/data_source/`）

官网续传根：本目录挂在 **`ntq_external`**（`package: core`，不可关）。  
用户 / 第三方数据源在 **`userspace/extension/data_source/`**，或已启用 custom 模块的 **`core/data_source/`**。

这里配置“要抓哪些数据”（`mapping.py`），以及“怎么抓”（`handlers/` + `providers/`）。
简单来说，先理解 3 个概念：

- `provider`：谁给您数据（比如 AKShare、Tushare、Sina、EastMoney）。
- `handler`：您怎么抓数据（调用哪个 API、传什么参数、怎么整理成统一格式）。
- `mapping`：这是串联整个数据获取流程的装配图。比如我从谁那里取数据（哪个provider）？取到数据后交给谁处理（对应哪个handler）？等等。我可以随时切换我的数据（甚至是完整数据的一部分）的来源和处理方式，也可以作为备选方案的快速切换开关

## 一分钟上手（用已有数据源“GDP”举例如何获取GDP数据）

注：GDP数据源已经存在Tushare版本的，如果您想直接跑起来，请：

1. 配置 Tushare 的认证 Token（见 `providers/tushare/auth_token.txt.example`）。
2. 打开 `mapping.py`，确认目标数据源 `is_enabled=True`。
3. 在仓库根目录运行：

```bash
python cli.py r gdp
```

---

## 简单理解现在的GDP是怎么配置的：从 0 创建一个新数据源（GDP 示例）

我们用“新增一个 GDP 数据源”来举例，只需要以下简单几步：

### Step 1）先给它一个不重复的名字

给我们的新的数据源起个独一无二的名字（也就是key），比如 `gdp_custom`。  

这个名字是机器用的名字，用来串联步骤，也可以当id用，这个名字会用在：
- `mapping.py` 里（作为配置 key）
- `handlers/` 目录里（作为 handler 模块名）

### Step 2）选择数据供应商 provider

先看 `providers/` 下现有 provider（Tushare / AKShare / EastMoney / Sina）里有没有您要的 GDP 接口。（如果您不想用这些 provider，可以自己按照已经存在的例子新建一个就可以了，在里边定义您要使用的 API 就行。详见[providers/README.md](providers/README.md)）

- **如果有**：直接复用，不用改 provider
- **如果没有**：按 `providers/README.md` 的例子给对应 provider 增加一个新 API 方法

例如：

```python
# core/modules/ntq_external/core/data_source/providers/my_provider/provider.py
class MyProvider(...):
    def get_gdp(self, start_date: str, end_date: str):
        # 调用您的外部接口，然后返回原始结果
        return self.client.fetch_gdp(start_date=start_date, end_date=end_date)
```

然后在 handler 里从上下文里的 `providers` 里取到这个 provider，再调用 `get_gdp(...)` 就可以了。

### Step 3）Handler 里定义钩子（`DataSourceHooks`）

Userspace 登记的类必须继承 **`DataSourceHooks`**（从 `core.modules.data_source.contracts` 导入）。框架会把它包进引擎内部的 `BaseHandler`：限流、多线程抓取、标准化与写库由引擎 + `settings.py` 驱动；您只覆盖需要定制的生命周期钩子（如 `on_after_fetch` / `on_before_save`）。官网续传包里多数 handler 是空壳 Hooks（逻辑在 core 官方 sync）；中转站 crawl 包（Drupal `crawl_handlers.zip`）才有完整抓取实现——**两套包勿混用**。

> DataSource 与目标表强绑定；没有表时先在 `userspace/extension/tables/` 或已启用 custom 模块的 `core/tables/` 声明 schema/model。

例如：

```python
# handlers/gdp_custom/handler.py
from core.modules.data_source.contracts import DataSourceHooks

class GdpCustomHooks(DataSourceHooks):
    def on_after_fetch(self, *, context, raw, **kwargs):
        # 可选：改写/校验抓到的数据；多数步骤可交给 settings + 引擎默认流程
        return raw
```

### Step 4）在 mapping 里把前面步骤串起来并启用

在 `mapping.py` 的 `DATA_SOURCES` 里增加：

- `handler`: 指向您刚写的 handler
- `depends_on`: 需要的依赖（如 `latest_completed_trading_date`）
- `is_enabled: True`

例如：

```python
# mapping.py（决定“跑哪个数据源”）
DATA_SOURCES = {
    "gdp_custom": {
        "handler": "gdp_custom.GdpCustomHooks",
        "is_enabled": True,
        "depends_on": ["latest_completed_trading_date"],
    }
}
```

完成后，运行：

```bash
python cli.py r gdp_custom
```

更新命令见知识库 [怎么更新行情](../../../../ntq_knowledge/wiki/wiki/ops/renew_data.md)。Handler 约定见 `core/modules/data_source/README.md`。

Handler 加载失败时，检查 `handler` 是否为 `<模块>.<类名>`，文件是否在 `handlers/<模块>/handler.py`。`depends_on` 里的数据源须已启用；保留名如 `latest_completed_trading_date` 拼写须正确。

## 样本股票池（开发环境）

`userspace/system/config/data/data.json` 中 `use_sample_stock_list: 500` 会**全局**限制股票 universe：

- 按股票拉取的数据源（K 线、指标等）只处理池内股票
- 按交易日全市场拉取的数据源（如 `stock_moneyflow`）写入前也会过滤池外 id
- `data_mgr.stock.list.load*` 只返回池内股票

启用样本池之前已经写入的全市场历史不会被下次更新删掉。要清掉池外旧行，需要手动处理或后续清理。

详见 [`userspace/system/config/README.md`](../../../../../userspace/system/config/README.md)。

---

```text
core/modules/ntq_external/core/data_source/
├── mapping.py              # 选择抓哪些数据、用哪个 handler、依赖关系
├── handlers/               # 各类数据的 handler（怎么抓 + 怎么清洗）
└── providers/              # 外部数据源 provider（Tushare/AKShare/...）
```
