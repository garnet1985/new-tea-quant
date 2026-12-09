"""工具清单。执行函数在 core/tools，不放进 ToolSpec。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.modules.agent_legacy.contracts import ToolSpec


def _object(properties: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def _string(description: str) -> Dict[str, str]:
    return {"type": "string", "description": description}


def _boolean(description: str) -> Dict[str, str]:
    return {"type": "boolean", "description": description}


def _integer(description: str) -> Dict[str, str]:
    return {"type": "integer", "description": description}


def _array(item_schema: Dict[str, Any], description: str = "") -> Dict[str, Any]:
    out: Dict[str, Any] = {"type": "array", "items": item_schema}
    if description:
        out["description"] = description
    return out


def _dim_filter_object(description: str) -> Dict[str, Any]:
    """stock_list_filter 侧：维度名 → 字符串数组。"""
    return {
        "type": "object",
        "description": description,
        "additionalProperties": _array(_string("维度取值")),
    }


_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name="web_search",
        description=(
            "网页搜索：新闻背景、历史事件、专有名词、公开策略类型/逻辑与知识。"
            "优先走 NTQ 远端 knowledge_brief（一次搜+总结）；无会员凭证时回退本机 deepseek。"
            "返回 brief/来源；对用户可不强制贴链接。禁止据此荐股、预测涨跌；"
            "精确现价请用 get_spot_quote，不要用本工具冒充成交价。"
        ),
        parameters=_object(
            {
                "query": _string("搜索词，1～128 字，例如 美联储 2024 年利率决议"),
                "count": _integer("返回条数，1～10，默认 5"),
            },
            ["query"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="get_spot_quote",
        description=(
            "查询单只 A 股准实时报价（价/涨跌/今开高低/昨收）。"
            "入参用 6 位代码（如 600036）或 000001.SZ。"
            "结构化源优先（AKShare→Tushare）；须向用户标明来源与 as_of，并附「非投资建议」。"
            "禁止荐股或据此做买卖决策；不是 Level-2/盘口终端。"
        ),
        parameters=_object(
            {
                "symbol": _string("A 股代码，如 600036 或 000001.SZ"),
            },
            ["symbol"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_dir",
        description=(
            "列出 userspace 下某一层目录（strategies/ 或 extensions/ 内）。"
            "不含密钥与 system。用于找策略/扩展路径。"
        ),
        parameters=_object(
            {
                "path": _string(
                    "相对 userspace 的目录，例如 strategies 或 extensions/tables；默认 strategies"
                ),
            },
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="search_files",
        description=(
            "在 userspace 允许树内按子串搜索文件内容（默认 *.py）。"
            "返回路径与行号；改文件前先 read_file。"
        ),
        parameters=_object(
            {
                "query": _string("要搜索的子串，例如 is_opportunity 或 ma20"),
                "path": _string("搜索根目录，相对 userspace，默认 strategies"),
                "glob": _string("文件 glob，默认 *.py"),
            },
            ["query"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_file",
        description=(
            "读取 userspace 内允许的文本文件（strategies/、extensions/，不含密钥）。"
            "改策略/标签仍用对应 write_* 整文件覆盖。"
        ),
        parameters=_object(
            {
                "path": _string(
                    "相对 userspace 的文件路径，例如 strategies/macd_cross/settings.py"
                ),
                "max_chars": _integer("最多返回字符数，默认约 1.2 万"),
                "start_line": _integer("从第几行开始读，默认 1"),
            },
            ["path"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="calculator",
        description=(
            "安全计算算术表达式（+ - * / **、括号，以及 abs/sqrt/log/round 等）。"
            "回测收益数字仍以报告工具为准，不要用计算器代替读报告。"
        ),
        parameters=_object(
            {"expression": _string("表达式，例如 (1+0.12)**3 - 1")},
            ["expression"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="handoff_work",
        description=(
            "把当前策略（或其它）作业转到专科 lane：tag / data_ext / data_ops。"
            "需要新建标签、建表/契约/数据源、或专门去续传数据时用；不要在 strategy 里硬做这些。"
            "转交后本轮工具白名单立刻切换，请直接继续专科工具；"
            "专科完成再 complete_work_handoff 接回。"
        ),
        parameters=_object(
            {
                "to_lane": _string("tag | data_ext | data_ops"),
                "to_kind": _string(
                    "可选。tag 默认 author；data_ops 默认 renew；"
                    "data_ext 必填 table / data_source / data_contract 等"
                ),
                "reason": _string("为何转交（短句，写入任务里程碑）"),
            },
            ["to_lane"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="complete_work_handoff",
        description=(
            "专科 lane（标签/数据扩展/续传）做完后接回原先的策略作业。"
            "接回后本轮白名单立刻恢复，可直接继续写策略/开跑，并向用户说明专科结果。"
        ),
        parameters=_object(
            {"note": _string("可选。专科结果摘要，写入里程碑")},
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="duckdb_file_locks",
        description=(
            "排查或清理占用本机 DuckDB 文件（userspace/system/db/*.duckdb）的进程。"
            "出现「文件被其他进程占用 / Conflicting lock」时先用本工具："
            "默认只列出；kill=true 结束卡死的 Python 占用；"
            "force=true 才允许结束 launcher/BFF。"
            "不删库、不删 .wal。"
        ),
        parameters=_object(
            {
                "kill": _boolean("true=结束可清理进程；默认 false 只列出"),
                "force": _boolean(
                    "true=连 launcher/BFF 一并结束；仅在确认可关界面时使用"
                ),
            },
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_url",
        description=(
            "抓取单个 http(s) 链接正文（Markdown）。用于用户给出的文档/公告链接。"
            "需要本机 deepseek API Key。禁止据此荐股。"
        ),
        parameters=_object(
            {
                "url": _string("完整 http(s) URL"),
                "max_chars": _integer("最多返回字符数"),
            },
            ["url"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="search_wiki",
        description=(
            "在 NTQ 产品说明书（ntq_wiki）内按关键字检索。"
            "用法/配置/钩子优先用本工具；外网新闻用 web_search。"
        ),
        parameters=_object(
            {"query": _string("关键字，例如 stock_list_filter 或 止损 stages")},
            ["query"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="lookup_framework_index",
        description=(
            "查框架「某某怎么算 / 在哪实现」快速索引：返回 wiki 路径、模块与核心文件。"
            "用户问夏普怎么算、指标在哪算、报告口径时先用本工具，再 search_wiki 打开 wiki。"
            "会员通道优先远端可运营索引；否则用本机 framework_index.md。"
        ),
        parameters=_object(
            {
                "query": _string("问题关键字，例如 夏普怎么算 或 Sortino"),
                "limit": _integer("最多返回条数，默认 5"),
            },
            ["query"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="lookup_settings_field",
        description=(
            "核验策略 settings.py 某字段是否仍生效。"
            "用户问「settings 里的 xxx 是做什么的」时先用本工具："
            "不在/已忽略就如实说，再 search_module_docs 或 search_wiki 找真正 SSOT；"
            "不要为每个字段写死专用说明书。"
        ),
        parameters=_object(
            {"field": _string("字段名，如 fees、goal、market_id；可 goal.stop_loss")},
            ["field"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="lookup_product_version",
        description=(
            "读取本机 NTQ 产品版本（core/system.json）。"
            "用户问「现在是不是 0.x.y / 当前版本」时必须用本工具，禁止凭记忆报号。"
            "可选 module（如 agent）附带该模块 module_info.version。"
        ),
        parameters=_object(
            {"module": _string("可选；模块名如 agent、strategy")},
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_module_docs",
        description=(
            "列出某核心模块可读的契约文档（API.md / USER_GUIDE / DECISIONS 等）。"
            "App 用法仍优先 search_wiki；wiki 没有再来这里。"
        ),
        parameters=_object(
            {"module": _string("模块目录名，如 market_rules、strategy")},
            ["module"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="search_module_docs",
        description=(
            "在各模块 API.md / docs 白名单文档内按关键字检索。"
            "wiki 不够时用来找模块契约；可限定 module。"
        ),
        parameters=_object(
            {
                "query": _string("关键字，例如 fee_components 或 mount"),
                "module": _string("可选；只搜该模块，如 market_rules"),
            },
            ["query"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_module_doc",
        description=(
            "读取某模块的一份契约文档全文（截断）。"
            "path 如 USER_GUIDE.md、API.md、docs/DECISIONS.md。"
        ),
        parameters=_object(
            {
                "module": _string("模块目录名，如 market_rules"),
                "path": _string("文档名或 docs/…，如 USER_GUIDE.md"),
            },
            ["module", "path"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="search_core_code",
        description=(
            "在核心模块源码（core/modules 或 infra）内按关键字搜 .py。"
            "wiki/模块文档不够、要看实现或挂载链路时再用；可限定 module。"
        ),
        parameters=_object(
            {
                "query": _string("关键字，例如 mount 或 fee_components"),
                "module": _string("可选；如 market_rules、strategy、infra"),
            },
            ["query"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_core_code",
        description=(
            "读取核心模块某 .py 的一段（默认最多约 120 行）。"
            "path 相对模块根，如 __init__.py；可用 start_line/end_line。"
        ),
        parameters=_object(
            {
                "module": _string("模块名，如 market_rules 或 infra"),
                "path": _string("相对路径，如 core/facade.py"),
                "start_line": _integer("起始行，默认 1"),
                "end_line": _integer("结束行；默认 start+119"),
            },
            ["module", "path"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="preview_data_rows",
        description=(
            "抽样读取本机行情行（验收 renew / 契约）。"
            "当前支持 stock.kline.daily|weekly|monthly + entity_id。"
            "不是实时行情终端。"
        ),
        parameters=_object(
            {
                "data_key": _string("如 stock.kline.daily"),
                "entity_id": _string("标的，如 600036.SH"),
                "limit": _integer("返回行数，默认 5，最大 20"),
                "start": _string("可选起始日 YYYYMMDD"),
                "end": _string("可选结束日 YYYYMMDD"),
                "term": _string("可选；默认从 data_key 推断 daily/weekly/monthly"),
            },
            ["data_key", "entity_id"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="trading_calendar",
        description=(
            "查询本机交易日历：某日是否开市、上一/下一开市日、最新已完成交易日；"
            "或 start+end 列出区间开市日。"
            "未传 market 时用 data.json default_market_id 对应日历键。不是实时行情。"
        ),
        parameters=_object(
            {
                "date": _string("要查的自然日 YYYYMMDD；省略则用今天"),
                "start": _string("区间起始 YYYYMMDD（与 end 同用）"),
                "end": _string("区间结束 YYYYMMDD（与 start 同用）"),
                "market": _string("日历 market 键（如 SSE/HKEX/NYSE）；省略则走 MarketRules"),
            },
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="run_python_snippet",
        description=(
            "在受限沙箱跑短 Python：列表/复利/分位等 calculator 不够用时。"
            "预置 math、statistics；须把最终值赋给 result。禁止 import/文件/网络/while。"
            "回测收益仍以 read_*_report 为准。"
        ),
        parameters=_object(
            {
                "code": _string(
                    "短脚本，例如 xs=[0.1,0.2,-0.05]; result=statistics.mean(xs)"
                ),
            },
            ["code"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="create_strategy",
        description=(
            "从空模板新建一个策略。先检查目录名和是否已存在，再复制模板、启用并写入 meta.key。"
            "目录已存在时不要覆盖。不检查行情数据是否已下载。成功后仍是空模板，信号逻辑要另写。"
        ),
        parameters=_object(
            {
                "key": _string(
                    "策略目录名，同时写入 meta.key。每一段以字母开头，只含字母、数字、下划线。例如 macd_cross。"
                )
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="write_strategy_files",
        description=(
            "覆盖已有策略的 strategy.py、settings.py 或 attribution.py。"
            "目录必须已经存在；至少提供一个文件正文。改了 strategy/settings 后调用 validate_strategy；"
            "只改 attribution 后可直接重跑归因。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "strategy_py": _string(
                    "strategy.py 全文。公开类继承 StrategyHooks，并实现 is_opportunity。可省略。"
                ),
                "settings_py": _string(
                    "settings.py 全文。必须有 settings 字典，meta.key 等于目录名，is_enabled 为 True。可省略。"
                ),
                "attribution_py": _string(
                    "attribution.py 全文。须含 attribution = { ... }。可省略。"
                ),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="validate_strategy",
        description=(
            "加载 strategy.py 和 settings.py。检查语法、meta.key 能否标识本策略"
            "（等于目录名/叶名，或经发现解析到同一文件夹）、is_enabled 为 True、"
            "公开类继承 StrategyHooks 并实现 is_opportunity。未通过则不要启动回测。不检查行情数据。"
        ),
        parameters=_object(
            {"key": _string("策略 meta.key 或相对路径，例如 rsi_v1 或 demo/regression/rsi/rsi_v1_baseline")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="set_strategy_enabled",
        description=(
            "启用或禁用策略（改写 settings.py 的 is_enabled）。"
            "未启用的策略不能 start_* / start_scan；新建脚手架默认已启用。"
        ),
        parameters=_object(
            {
                "key": _string("策略 meta.key 或相对路径"),
                "is_enabled": _boolean("true=启用，false=禁用"),
            },
            ["key", "is_enabled"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_enumerate",
        description=(
            "对已启用且通过校验的策略启动枚举，并立刻返回。不要等待跑完。"
            "回测区间用 settings 里的 start_date / end_date，不要在参数里传年数或股票数量。"
            "任务完成前不要给出机会数。同指纹想强制重跑时传 ignore_cache=true。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "ignore_cache": _boolean("true=忽略缓存强制重跑；默认 false"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_price_factor",
        description=(
            "对已启用且通过校验的策略启动价格回测，并立刻返回。不要等待跑完。"
            "缺同指纹机会盘点产物时会先补跑机会盘点。区间用 settings，不要传年数或股票数量。"
            "任务完成前不要给出收益数字。同指纹想强制重跑时传 ignore_cache=true。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "ignore_cache": _boolean("true=忽略缓存强制重跑；默认 false"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_portfolio",
        description=(
            "对已启用且通过校验的策略启动资金模拟，并立刻返回。不要等待跑完。"
            "区间用 settings，不要传年数或股票数量。任务完成前不要给出收益数字。"
            "同指纹想强制重跑时传 ignore_cache=true。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "ignore_cache": _boolean("true=忽略缓存强制重跑；默认 false"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_simulate",
        description=(
            "依次启动枚举、价格回测、资金模拟，任一层失败即停，并立刻返回。不要等待跑完。"
            "区间用 settings，不要传年数或股票数量。任务完成前不要给出结果数字。"
            "同指纹想强制重跑时传 ignore_cache=true。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "ignore_cache": _boolean("true=忽略缓存强制重跑；默认 false"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_attribute_enumerate",
        description=(
            "启动机会盘点层归因，并立刻返回。须已有该层主 version；"
            "归因参数配置在该策略目录的 attribution.py 中，此处只需传当前策略的 key。"
            "任务完成前不要给出归因结论。强制重跑传 ignore_cache=true。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "ignore_cache": _boolean("true=忽略缓存强制重跑；默认 false"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_attribute_price",
        description=(
            "启动价格层归因，并立刻返回。须已有该层主 version；"
            "归因参数配置在该策略目录的 attribution.py 中，此处只需传当前策略的 key。"
            "任务完成前不要给出归因结论。强制重跑传 ignore_cache=true。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "ignore_cache": _boolean("true=忽略缓存强制重跑；默认 false"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_attribute_portfolio",
        description=(
            "启动资金层归因，并立刻返回。须已有该层主 version；"
            "归因参数配置在该策略目录的 attribution.py 中，此处只需传当前策略的 key。"
            "任务完成前不要给出归因结论。强制重跑传 ignore_cache=true。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "ignore_cache": _boolean("true=忽略缓存强制重跑；默认 false"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="write_strategy_rolling",
        description=(
            "覆盖已有策略的 rolling.py（须含 rolling = { windows: [...] }）。"
            "目录必须已存在；改完后 validate_strategy_rolling，通过后再 start_rolling。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "rolling_py": _string(
                    "rolling.py 全文。须含 rolling 字典与 windows 列表。"
                ),
            },
            ["key", "rolling_py"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="validate_strategy_rolling",
        description=(
            "校验策略目录 rolling.py 的窗口列表。未通过则不要 start_rolling。"
            "不跑批；三层回测是否齐全由 start_rolling / 就绪检查负责。"
        ),
        parameters=_object(
            {"key": _string("策略 meta.key 或相对路径")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_rolling",
        description=(
            "按策略目录里的 rolling.py 启动滚动对照，并立刻返回。"
            "须先有合法 rolling.py 且三层回测齐全。任务完成前不要给出对照结论；"
            "结束后用 read_rolling_report。强制重跑传 ignore_cache=true。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "ignore_cache": _boolean("true=忽略缓存强制重跑；默认 false"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="check_scan_readiness",
        description=(
            "检查扫描数据门禁；可选传策略 key 看该策略能否开扫。"
            "扫不了时先用本工具拿 block_reason，再用白话解释；"
            "需要更新数据时先征得同意再 start_data_renew，不要擅自全量 renew。"
        ),
        parameters=_object(
            {
                "key": _string(
                    "可选。策略 meta.key；省略则只查全局数据门禁"
                ),
            },
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_scan",
        description=(
            "扫描该策略在当前交易日的机会，并立刻返回。任务完成前不要给出股票名单。"
            "开扫前宜先 check_scan_readiness；门禁未过不要硬扫。"
        ),
        parameters=_object(
            {"key": _string("已存在的策略目录名，例如 macd_cross")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_progress",
        description="按任务 id 读取进度摘要。任务状态不是 completed 时不要给出结果数字。",
        parameters=_object(
            {"task_id": _string("启动类工具返回的任务 id")},
            ["task_id"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="cancel_job",
        description=(
            "尝试取消长任务（task_id / job_id）。"
            "仅当任务还在队列、尚未开跑时才能真取消；"
            "已经开始跑的回测/扫描/续传无法停下——"
            "工具会如实返回，禁止对用户说「已停止」或「正在取消」。"
            "卡住僵死任务不在本工具范围（管道坞「放弃」）。"
        ),
        parameters=_object(
            {
                "task_id": _string("启动类工具返回的任务 id（与 job_id 同义）"),
            },
            ["task_id"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="export_strategy_package",
        description=(
            "导出策略交流包为 zip，写入 userspace/system/agent/exports/。"
            "默认 scope=bundle（含依赖）；scope=strategy 仅策略目录。"
            "返回相对 path，可交给用户或再 import_strategy_package。"
        ),
        parameters=_object(
            {
                "key": _string("策略 meta.key 或相对路径"),
                "scope": _string("bundle（默认）或 strategy"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="import_strategy_package",
        description=(
            "从 userspace 相对路径导入策略 zip。"
            "默认 dry_run=true 只预览冲突；确认后再 dry_run=false。"
            "force=覆盖；skip_existing=跳过已有；二者不可同开。"
            "path 须在 strategies/、tags/、modules/ 或 system/agent/ 下。"
        ),
        parameters=_object(
            {
                "path": _string(
                    "相对 userspace，如 system/agent/exports/xxx.zip"
                ),
                "dry_run": _boolean("true=只预览（默认）；false=真正写入"),
                "force": _boolean("冲突时覆盖；默认 false"),
                "skip_existing": _boolean("冲突时跳过；默认 false"),
            },
            ["path"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_custom_modules",
        description=(
            "列出 package=custom 的代码模块（名/启用/健康）。"
            "data_ext 建表前用本工具选 module；可选 enabled_only。"
        ),
        parameters=_object(
            {"enabled_only": _boolean("true=只列启用且健康；默认 false")},
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="preview_disable_module",
        description=(
            "预览关闭某 custom 模块时会连带关掉哪些下游。"
            "关模块前先用本工具，再征得同意后 set_module_enabled cascade=true。"
        ),
        parameters=_object(
            {"name": _string("模块名，如 ntq_demo")},
            ["name"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="set_module_enabled",
        description=(
            "启用或关闭 custom（或 typed）模块；不能改 core。"
            "关且有下游时须 cascade=true（先 preview_disable_module 并征得同意）。"
            "开之前依赖须已满足。"
        ),
        parameters=_object(
            {
                "name": _string("模块名，如 ntq_demo"),
                "is_enabled": _boolean("true=启用，false=关闭"),
                "cascade": _boolean("关闭时连带下游；默认 false"),
            },
            ["name", "is_enabled"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_strategy_summaries",
        description=(
            "列出本机策略及最新执行报告摘要（默认资金层 portfolio）。"
            "每项含 display_name 与 meta.key（字段名 key）；不含路径 id。"
            "对用户陈述时用展示名，最多括号里带 key；禁止据此给投资建议。"
            "layer 可省略，为 enum、price 或 portfolio。"
        ),
        parameters=_object(
            {"layer": _string("enum、price 或 portfolio；省略则 portfolio")},
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_execution_report",
        description=(
            "读取枚举、价格或资金层的执行报告摘要。"
            "单层传 layer=enum|price|portfolio；"
            "默认收尾请一次传 layers=[\"enum\",\"price\"]（少一轮），不要拆成两次调用。"
            "资金层另读 layer=portfolio（须用户已确认资金模拟）。"
            "version_id 可省略。不要编造摘要里没有的数字。"
        ),
        parameters=_object(
            {
                "key": _string("策略 meta.key 或相对路径，例如 rsi_v1"),
                "layer": _string("单层：enum、price 或 portfolio（与 layers 二选一）"),
                "layers": {
                    "type": "array",
                    "description": "多层一次读，如 [\"enum\",\"price\"]；与 layer 二选一",
                    "items": {"type": "string"},
                },
                "version_id": _string("版本号，例如 3。省略则读最新主版本"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_attribution_report",
        description=(
            "读取一层归因报告的结论和敏感度排名。layer 为 enum、price 或 portfolio。"
            "group_id 可省略，省略时读最新一组。改进时一次只改敏感度最高的一个参数。"
        ),
        parameters=_object(
            {
                "key": _string("策略目录名，例如 macd_cross"),
                "layer": _string("enum、price 或 portfolio"),
                "group_id": _string("归因组号。省略则读最新一组"),
            },
            ["key", "layer"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_scan_report",
        description=(
            "读取一次扫描的摘要和前几条机会。date 可省略，省略时读最新一天。"
            "不要补充名单里没有的股票。"
        ),
        parameters=_object(
            {
                "key": _string("策略目录名，例如 macd_cross"),
                "date": _string("扫描日，例如 20260101。省略则读最新一天"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_rolling_report",
        description=(
            "读取当前主 version 的滚动对照报告。不要编造报告里没有的数字。"
        ),
        parameters=_object(
            {"key": _string("策略目录名，例如 macd_cross")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_strategy_entity_report",
        description=(
            "用户点名某只股票、问它在本次回测里表现如何时使用。"
            "按策略 key + stock_id 读该 version 下机会盘点/价格/资金层实体摘要。"
            "只用返回字段解释；没有该股就说明本版本结果里没有。"
        ),
        parameters=_object(
            {
                "key": _string("策略 meta.key 或相对路径"),
                "stock_id": _string("股票代码，例如 600519.SH"),
                "version_id": _string("可选。回测主版本号；默认最新有报告的版本"),
                "layer": _string("可选。enum / price / portfolio；默认三层都试"),
            },
            ["key", "stock_id"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_strategy_entities",
        description=(
            "读某层 entity_list 榜（enum/price），按 sort_by 排序返回前若干只。"
            "overall 摘要不够、要看贡献股或点名解读前先用；禁止据此荐股。"
        ),
        parameters=_object(
            {
                "key": _string("策略 meta.key 或相对路径"),
                "layer": _string("enum 或 price；默认 price"),
                "version_id": _string("可选主版本号"),
                "limit": _integer("返回条数，默认 12，最大 40"),
                "sort_by": _string("排序字段，默认 avg_roi；enum 可用 opportunities"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_sim_series",
        description=(
            "读资金净值（portfolio/equity）或单票价格累计 ROI（price/cum_exit_roi）曲线摘要。"
            "自动降采样；解释走势只用返回点，禁止荐股。"
        ),
        parameters=_object(
            {
                "key": _string("策略 meta.key 或相对路径"),
                "layer": _string("portfolio（默认）或 price"),
                "metric": _string("portfolio 用 equity；price 用 cum_exit_roi"),
                "entity_id": _string("price 层必填，如 600519.SH"),
                "version_id": _string("可选；默认 latest"),
                "start_date": _string("可选 YYYYMMDD"),
                "end_date": _string("可选 YYYYMMDD"),
                "max_points": _integer("采样点数，默认 40"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="patch_strategy_settings",
        description=(
            "用 JSON 片段浅合并 settings 顶层键（如只改 goal/simulation/data），"
            "不必整文件 write_strategy_files。"
            "嵌套块按顶层键整体替换；改完 validate_strategy。"
        ),
        parameters=_object(
            {
                "key": _string("策略 meta.key 或相对路径"),
                "patch": {
                    "type": "object",
                    "description": "要合并的 settings 顶层键对象",
                    "additionalProperties": True,
                },
            },
            ["key", "patch"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="delete_strategy_version",
        description=(
            "删除某个回测主 version 产物（含挂靠归因/滚动）。不改 settings。"
            "不可恢复；须用户同意后传 confirm=true。"
        ),
        parameters=_object(
            {
                "key": _string("策略 meta.key 或相对路径"),
                "version_id": _string("版本号，如 3 或 v3"),
                "confirm": _boolean("必须 true 才执行删除"),
            },
            ["key", "version_id", "confirm"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="prune_strategy_scans",
        description=(
            "按保留策略清理旧扫描日目录。须 confirm=true；可选 max_versions。"
        ),
        parameters=_object(
            {
                "key": _string("策略 meta.key 或相对路径"),
                "max_versions": _integer("可选保留天数上限"),
                "confirm": _boolean("必须 true 才执行"),
            },
            ["key", "confirm"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_markets",
        description="列出可用 market_id（策略 settings.market_id）。只读。",
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="describe_market",
        description=(
            "只读某市场规则摘要（费用/交收/T+N/涨跌停门闸等）。"
            "不切换进程挂载；省略 market_id 则用默认市场。"
        ),
        parameters=_object(
            {"market_id": _string("可选，如 CN 或 SSE 对应配置 id")},
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="create_tag",
        description=(
            "从空模板新建一个标签场景。先检查目录名和是否已存在，再复制模板、启用并写入 meta.key。"
            "目录已存在时不要覆盖。成功后仍是空模板，打标逻辑要另写。"
        ),
        parameters=_object(
            {
                "key": _string(
                    "标签相对路径，同时作为目录名；meta.key 写叶名。"
                    "每一段以字母开头，只含字母、数字、下划线。例如 market_cap_tier 或 demo/rsi_band。"
                )
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="write_tag_files",
        description=(
            "覆盖已有标签的 tag.py 或 settings.py。"
            "目录必须已经存在；至少提供一个文件正文。改完后调用 validate_tag。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的标签相对路径，例如 market_cap_tier"),
                "tag_py": _string(
                    "tag.py 全文。公开类继承 TagHooks，并实现 calculate_tag。可省略。"
                ),
                "settings_py": _string(
                    "settings.py 全文。必须有 settings 字典，含 meta.key、tag_definitions，"
                    "is_enabled 为 True。可省略。"
                ),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="validate_tag",
        description=(
            "加载 tag.py 和 settings.py。检查语法、meta.key、is_enabled、"
            "tag_definitions、公开类继承 TagHooks 并实现 calculate_tag。"
            "未通过则不要启动打标。"
        ),
        parameters=_object(
            {"key": _string("标签 meta.key 或相对路径，例如 market_cap_tier")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="set_tag_enabled",
        description=(
            "启用或禁用标签（改写 settings.py 的 is_enabled）。"
            "未启用不能 start_tag。"
        ),
        parameters=_object(
            {
                "key": _string("标签 meta.key 或相对路径"),
                "is_enabled": _boolean("true=启用，false=禁用"),
            },
            ["key", "is_enabled"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_tag",
        description=(
            "对已启用且通过校验的标签启动计算，并立刻返回。不要等待跑完。"
            "区间与更新模式用 settings（默认 incremental）。任务完成前不要给出写入条数。"
        ),
        parameters=_object(
            {"key": _string("已存在的标签相对路径或 meta.key")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_tag_summaries",
        description=(
            "列出本机标签及最新性能报告摘要。"
            "用于客观陈述已算好的标签；不要据此给投资建议。"
        ),
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="read_tag_report",
        description=(
            "读取标签性能报告摘要。version_id 可省略，省略时读最新版本。"
            "不要编造摘要里没有的数字。"
        ),
        parameters=_object(
            {
                "key": _string("标签 meta.key 或相对路径"),
                "version_id": _string("版本号，例如 3。省略则读最新"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    # --- data 底层工具链（少用；供其它工具/建扩展表探查）---
    ToolSpec(
        name="list_data_tables",
        description=(
            "列出已注册逻辑表名。owner=all|sys|cust。"
            "只读；写系统表结构前须警告用户并确认，且不要改 core/tables。"
        ),
        parameters=_object(
            {"owner": _string("过滤：all（默认）/ sys / cust")},
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="describe_data_table",
        description=(
            "只读描述一张已注册表的字段摘要。"
            "对 sys_* 仅可查看；结构性变更须警告+确认，且不得写入 core/tables。"
        ),
        parameters=_object(
            {"table_name": _string("逻辑表名，例如 sys_data_stock_list 或 cust_data_my_signals")},
            ["table_name"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_data_contract_keys",
        description="列出可用 data_key，供策略/标签 settings.data.base 选用。只读。",
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="list_data_sources",
        description="列出已启用数据源及其绑定表（renew 目标）。只读。",
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="check_data_freshness",
        description="读取本机数据结束日/新鲜度摘要。只读；不要编造日期。",
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="list_indicators",
        description=(
            "列出可用技术指标名，供 settings.data.base.indicators 选用。只读。"
        ),
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="list_stock_pool_dimensions",
        description=(
            "列出 stock_list_filter 可用维度与选项（area/industry/board/market/list_status）。"
            "可选 dim 只返回一维；value 可直接写入 settings。"
        ),
        parameters=_object(
            {
                "dim": _string(
                    "可选：area、industry、board、market、list_status；省略则全部"
                ),
            },
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="preview_stock_filter",
        description=(
            "按 include/exclude 干跑本机股票池，返回命中数量与少量样本 id。"
            "写 settings.data.stock_list_filter 或定测试样本前先用；不是荐股。"
        ),
        parameters=_object(
            {
                "include": _dim_filter_object(
                    "纳入：如 {\"market\":[\"SSE\"],\"list_status\":[\"L\"]}"
                ),
                "exclude": _dim_filter_object("排除：如 {\"industry\":[\"银行\"]}"),
                "sample_limit": _integer("返回样本 id 条数，默认 12，最大 50"),
            },
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_data_renew",
        description=(
            "启动数据源更新并立刻返回。可选 source（表名或 data source key）、force。"
            "完成前不要编造行数或新鲜度；用 read_renew_progress 看进度。"
        ),
        parameters=_object(
            {
                "source": _string(
                    "可选。表名或数据源 key；省略则更新所有需要 renew 的源"
                ),
                "force": _boolean("是否强制全量；默认 false"),
            },
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_renew_progress",
        description=(
            "读取数据更新进度（tasks/progress）。未完成时不要声称已更新成功。"
        ),
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="create_table",
        description=(
            "在指定启用的 custom 模块 tables/ 从空模板新建用户表骨架。"
            "须传 module（写入启用的 custom 模块 tables/）。"
            "表名须 cust_{kind}_主题；禁止写入 core/tables 或使用 sys_。"
        ),
        parameters=_object(
            {
                "key": _string(
                    "表目录相对路径，例如 my_signals 或 demo/signals。"
                    "每段以字母开头，只含字母、数字、下划线。"
                ),
                "module": _string("目标 custom 模块名（userspace/modules/<id>）"),
                "kind": _string("表种类：data（默认）/ map / cache / tmp / meta"),
                "table_name": _string(
                    "可选。schema.name，须 cust_{kind}_主题；省略则按目录叶名生成"
                ),
            },
            ["key", "module"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="write_table_files",
        description=(
            "覆盖已有 userspace 表的 schema.py 或 model.py。"
            "name 必须是 cust_*；改完后调用 validate_table。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的表目录相对路径"),
                "schema_py": _string("schema.py 全文。须含 schema 字典。可省略。"),
                "model_py": _string("model.py 全文。公开类继承 DbBaseModel。可省略。"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="validate_table",
        description=(
            "校验 userspace 表的 schema/model，并尝试注册到 DataManager。"
            "未通过则不要 ensure_physical_table。"
        ),
        parameters=_object(
            {"key": _string("表目录相对路径，例如 my_signals")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="ensure_physical_table",
        description=(
            "对已通过校验的 cust_* 用户表调用 create_table() 确保物理表存在。"
            "系统表（sys_* / core/tables）一律拒绝。"
        ),
        parameters=_object(
            {"key": _string("表目录相对路径")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="create_data_source",
        description=(
            "在指定启用的 custom 模块 data_source/handlers 从空模板新建 handler 骨架。"
            "须传 module（写入启用的 custom 模块 data_source/）。"
        ),
        parameters=_object(
            {
                "key": _string(
                    "handler 目录相对路径，例如 my_src 或 demo/my_src。"
                    "每段以字母开头，只含字母、数字、下划线。"
                ),
                "module": _string("目标 custom 模块名"),
                "hooks_class_name": _string(
                    "可选。DataSourceHooks 子类名；省略则按目录叶名生成 XxxHooks"
                ),
            },
            ["key", "module"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="write_data_source_files",
        description=(
            "覆盖已有 userspace handler 的 handler.py 或 settings.py。"
            "settings 须定义 settings={...}；改完后 register_data_source（若未登记）再 validate_data_source。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的 handler 目录相对路径"),
                "handler_py": _string("handler.py 全文。须继承 DataSourceHooks。可省略。"),
                "settings_py": _string("settings.py 全文。须含 settings 字典。可省略。"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="register_data_source",
        description=(
            "把数据源写入 mapping.py 的 DATA_SOURCES（扁平 key）。"
            "handler 形如 my_src.MySrcHooks；嵌套目录用点分路径。"
        ),
        parameters=_object(
            {
                "key": _string("mapping 扁平 key，例如 my_src（不要斜杠）"),
                "handler": _string("模块.类名，例如 my_src.MySrcHooks"),
                "is_enabled": _boolean("是否启用，默认 true"),
                "depends_on": _array(
                    _string("依赖的 mapping key 或保留字"),
                    "依赖列表，可为其他数据源 key 或 latest_completed_trading_date",
                ),
                "weight": _integer("越大越先执行；可省略"),
            },
            ["key", "handler"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="validate_data_source",
        description=(
            "按 mapping key 校验 settings、handler 类与绑定表是否已注册。"
            "不执行 renew；未通过则不要拉取。"
        ),
        parameters=_object(
            {"key": _string("mapping 扁平 key，例如 my_src")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="create_data_contract",
        description=(
            "在指定启用的 custom 模块 data_contract/ 从 contract_example 新建契约骨架。"
            "须传 module（写入启用的 custom 模块 data_contract/）。"
        ),
        parameters=_object(
            {
                "key": _string(
                    "契约目录相对路径，例如 my_feed。"
                    "每段以字母开头，只含字母、数字、下划线。"
                ),
                "module": _string("目标 custom 模块名"),
                "data_key": _string("点分 data_key，如 my.feed.data；省略则按目录名生成"),
                "const_name": _string("USER_DATA_KEY 常量名，SCREAMING_SNAKE；可省略"),
                "contract_type": _string("time_series 或 non_time_series（默认）"),
                "scope": _string("global（默认）或 per_entity"),
                "list_data_key": _string("scope=per_entity 时必填，如 stock.list"),
                "display_name": _string("展示名；可省略"),
            },
            ["key", "module"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="write_data_contract_files",
        description=(
            "覆盖已有 userspace 契约的 declaration.py / contract.py / "
            "issued.py / schema.py。"
            "改完后 register_data_contract_key（若未登记）再 validate_data_contract。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的契约目录相对路径"),
                "declaration_py": _string(
                    "declaration.py 全文。须导出 *_DECLARATION。可省略。"
                ),
                "contract_py": _string(
                    "contract.py 全文。须继承 BaseContract。可省略。"
                ),
                "issued_py": _string(
                    "issued.py 全文（可选专用句柄子类）。可省略。"
                ),
                "schema_py": _string("schema.py 全文。可省略。"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="register_data_contract_key",
        description=(
            "把 data_key 写入 userspace data_keys.py 的 USER_DATA_KEY。"
            "declaration 的 meta.key 必须等于该 data_key。"
        ),
        parameters=_object(
            {
                "const_name": _string("常量名，如 MY_FEED_DATA"),
                "data_key": _string("点分键，如 my.feed.data"),
            },
            ["const_name", "data_key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="validate_data_contract",
        description=(
            "校验 userspace 契约 declaration/loader，确认 data_key 已登记，并默认 reload 生效。"
            "未通过则不要在策略里引用该键。"
        ),
        parameters=_object(
            {
                "key": _string("契约目录相对路径，例如 my_feed"),
                "reload": _boolean("是否 reload 发现缓存，默认 true"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="describe_data_contract",
        description="只读描述一个已发现 data_key 的 meta 摘要。",
        parameters=_object(
            {"data_key": _string("如 stock.kline.daily 或 my.feed.data")},
            ["data_key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_series_relations",
        description="列出已发现的序列关系场景（key / 展示名 / 序列条数）。只读。",
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="describe_series_relation",
        description="只读描述一个序列关系场景的 settings 摘要。",
        parameters=_object(
            {"key": _string("场景目录相对路径或 meta.key，例如 cn_index_vs_lpr")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="create_series_relation",
        description=(
            "在 userspace/modules/ntq_series_relation/series_relation 从空模板新建场景骨架。"
            "目录已存在时不要覆盖；发现即注册，无需 mapping。"
        ),
        parameters=_object(
            {
                "key": _string(
                    "场景目录相对路径，例如 my_compare。"
                    "每段以字母开头，只含字母、数字、下划线。"
                ),
                "display_name": _string("展示名；可省略，默认用目录叶名"),
            },
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="write_series_relation_settings",
        description=(
            "覆盖已有序列关系场景的 settings.py。"
            "须含 settings={...}、meta.key 与非空 series；meta.key 会强制对齐目录叶名。"
            "改完后 validate_series_relation。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的场景目录相对路径"),
                "settings_py": _string("settings.py 全文"),
            },
            ["key", "settings_py"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="validate_series_relation",
        description=(
            "校验序列关系 settings（data_key 须为已发现时序契约等）。"
            "未通过则不要 run_series_relation。"
        ),
        parameters=_object(
            {"key": _string("场景目录相对路径，例如 my_compare")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="run_series_relation",
        description=(
            "对已通过校验的序列关系场景同步跑批，写入 results/。"
            "需要本地已有对应行情/宏观数据。"
        ),
        parameters=_object(
            {"key": _string("场景 meta.key 或相对路径")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="list_post_process_adapters",
        description="列出 userspace 扫描后处理 Adapter 摘要。只读。",
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="list_post_process_processors",
        description="列出 userspace PostProcessor 方案摘要。只读。",
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="describe_post_process_adapter",
        description="只读描述一个 Adapter（校验/就绪状态摘要）。",
        parameters=_object(
            {"name": _string("adapter 目录名，例如 presenter")},
            ["name"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="describe_post_process_processor",
        description="只读描述一个 PostProcessor 方案。",
        parameters=_object(
            {"key": _string("post_processor key，例如 presenter")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="create_post_process_adapter",
        description=(
            "在指定启用的 custom 模块 post_process/adapters 从空模板新建 Adapter。"
            "须传 module（写入启用的 custom 模块 post_process/adapters）。"
        ),
        parameters=_object(
            {
                "name": _string("adapter 目录名，单段，字母开头"),
                "module": _string("目标 custom 模块名"),
                "display_name": _string("展示名；可省略"),
            },
            ["name", "module"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="write_post_process_adapter_files",
        description=(
            "覆盖已有 Adapter 的 adapter.py 或 settings.py。"
            "须继承 BaseAdapter 并实现 run；改完后 validate_post_process_adapter。"
        ),
        parameters=_object(
            {
                "name": _string("已存在的 adapter 目录名"),
                "adapter_py": _string("adapter.py 全文。可省略。"),
                "settings_py": _string("settings.py 全文。可省略。"),
            },
            ["name"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="validate_post_process_adapter",
        description="校验 Adapter 可加载（BaseAdapter 子类、可实例化）。",
        parameters=_object(
            {"name": _string("adapter 目录名")},
            ["name"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="create_post_process_processor",
        description=(
            "在指定 custom 模块下新建 PostProcessor JSON 骨架（默认 is_enabled=false）。"
            "须传 module；可选预挂 adapter_name。"
        ),
        parameters=_object(
            {
                "key": _string("方案目录名 / key，单段"),
                "module": _string("目标 custom 模块名"),
                "name": _string("展示名；可省略"),
                "adapter_name": _string("可选，预写入 adapters 的 adapter 名"),
                "is_enabled": _boolean("是否启用，默认 false"),
            },
            ["key", "module"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="write_post_process_processor",
        description=(
            "覆盖 post_processor.json 全文。"
            "须含 adapters 对象；key 会强制对齐目录名。改完后 validate。"
        ),
        parameters=_object(
            {
                "key": _string("方案 key"),
                "json_body": _string("post_processor.json 全文"),
            },
            ["key", "json_body"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="validate_post_process_processor",
        description=(
            "校验 PostProcessor 声明、所引用 Adapter 与 depends_on 拓扑。"
            "启用前须通过。"
        ),
        parameters=_object(
            {"key": _string("方案 key")},
            ["key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="set_post_processor_enabled",
        description=(
            "开关单个 PostProcessor 方案（写入 post_processor.json 的 is_enabled）。"
            "关闭后扫描不会再跑该方案。"
        ),
        parameters=_object(
            {
                "key": _string("方案 key"),
                "is_enabled": _boolean("是否启用"),
            },
            ["key", "is_enabled"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="set_post_process_run_enabled",
        description=(
            "开关工作区级「扫描后是否跑后处理」。关闭后所有方案都不会跑。"
        ),
        parameters=_object(
            {"enabled": _boolean("是否允许扫描后处理")},
            ["enabled"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="get_post_process_run_enabled",
        description="读取工作区级扫描后处理总开关。只读。",
        parameters=_object({}, []),
        implemented=True,
    ),
    ToolSpec(
        name="run_post_process",
        description=(
            "用策略已有扫描日产物显式试跑某个 PostProcessor（忽略 is_enabled）。"
            "须 processor_key + strategy_key；date 可省略用最新扫描日。"
            "不是荐股；扫描后自动跑仍看方案启用与总开关。"
        ),
        parameters=_object(
            {
                "processor_key": _string("方案 key，如 presenter"),
                "strategy_key": _string("策略 meta.key 或相对路径"),
                "date": _string("可选扫描日 YYYYMMDD"),
                "limit": _integer("最多载入机会条数，默认 80"),
            },
            ["processor_key", "strategy_key"],
        ),
        implemented=True,
    ),
)


def _builtin_names() -> frozenset[str]:
    return frozenset(spec.name for spec in _TOOLS)


def _userspace_specs() -> List[ToolSpec]:
    from core.modules.agent_legacy.core.code.userspace.tools import list_userspace_tool_specs

    return list_userspace_tool_specs(builtin_names=_builtin_names())


class ToolCatalog:
    """已登记工具的只读清单（内置 + userspace 新增）。"""

    def list_tools(self) -> List[ToolSpec]:
        return list(_TOOLS) + _userspace_specs()

    def get(self, name: str) -> ToolSpec | None:
        key = str(name or "").strip()
        for spec in _TOOLS:
            if spec.name == key:
                return spec
        for spec in _userspace_specs():
            if spec.name == key:
                return spec
        return None

    def builtin_names(self) -> frozenset[str]:
        return _builtin_names()
