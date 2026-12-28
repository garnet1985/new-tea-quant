"""工具清单。执行函数在 core/tools，不放进 ToolSpec。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.modules.agent.contracts import ToolSpec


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
            "列目录。root=userspace（默认）列 strategies 等；"
            "root=module_doc 须 module，列出该模块契约文档。"
            "root=core 请改用 search_files。"
        ),
        parameters=_object(
            {
                "root": _string("userspace（默认）| module_doc"),
                "path": _string(
                    "userspace：相对目录，默认 strategies"
                ),
                "module": _string("module_doc：模块名，如 market_rules"),
            },
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="search_files",
        description=(
            "按子串搜文件。root=userspace（默认 *.py）；"
            "root=module_doc 搜模块契约文档（可限定 module）；"
            "root=core 搜 core/modules 或 infra 源码（可限定 module）。"
            "改文件前先 read_file。"
        ),
        parameters=_object(
            {
                "root": _string("userspace（默认）| module_doc | core"),
                "query": _string("要搜索的子串"),
                "path": _string("userspace：搜索根，默认 strategies"),
                "glob": _string("userspace：文件 glob，默认 *.py"),
                "module": _string("module_doc/core：可选限定模块"),
            },
            ["query"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_file",
        description=(
            "读文件。root=userspace（默认）读 userspace 文本；"
            "root=module_doc 读模块契约（须 module+path，如 API.md）；"
            "root=core 读核心 .py 片段（须 module+path；可选 start_line/end_line）。"
            "App 用法仍优先 search_knowledge；改策略/标签用对应 ops。"
        ),
        parameters=_object(
            {
                "root": _string("userspace（默认）| module_doc | core"),
                "path": _string(
                    "userspace：相对路径；module_doc/core：相对模块根"
                ),
                "module": _string("module_doc/core：模块名，如 market_rules、infra"),
                "max_chars": _integer("userspace：最多返回字符数"),
                "start_line": _integer("起始行，默认 1"),
                "end_line": _integer("core：结束行；默认 start+119"),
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
        name="search_knowledge",
        description=(
            "统一检索 NTQ 产品知识（wiki 说明书 + framework_index）。"
            "scope=wiki（默认）查用法/配置；scope=index 查「怎么算/在哪」；"
            "scope=all 两者都查。外网新闻用 web_search；模块契约用 read_file/search_files root=module_doc。"
        ),
        parameters=_object(
            {
                "query": _string("关键字，例如 夏普怎么算 或 止损 stages"),
                "scope": _string("wiki | index | all，默认 wiki"),
                "limit": _integer("最多返回条数"),
            },
            ["query"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="read_knowledge_doc",
        description=(
            "读取 wiki 说明书页正文（目录选卡后的正文喂给）。"
            "path 为 wiki 相对路径（如 wiki/strategy/run_backtest.md）。"
        ),
        parameters=_object({"path": _string("wiki 相对路径")}, ["path"]),
        implemented=True,
    ),
    ToolSpec(
        name="lookup_settings_field",
        description=(
            "核验策略 settings.py 某字段是否仍生效。"
            "用户问「settings 里的 xxx 是做什么的」时先用本工具："
            "不在/已忽略就如实说，再 search_files root=module_doc 或 search_knowledge 找真正 SSOT；"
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
            "回测收益仍以 read_report 为准。"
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
        name="strategy_ops",
        description=(
            "统一策略写作操作。"
            "action=create 从空模板新建；write 覆盖 strategy/settings/attribution；"
            "validate 加载校验（未通过勿开跑）；enable 改 is_enabled；"
            "patch 浅合并 settings 顶层键；write_rolling / validate_rolling 管 rolling.py。"
            "写完 strategy/settings 后 validate；跑批用 start_strategy_job。"
        ),
        parameters=_object(
            {
                "action": _string(
                    "create | write | validate | enable | patch | "
                    "write_rolling | validate_rolling"
                ),
                "key": _string("策略目录名 / meta.key 或相对路径"),
                "strategy_py": _string("write：strategy.py 全文，可省略"),
                "settings_py": _string("write：settings.py 全文，可省略"),
                "attribution_py": _string("write：attribution.py 全文，可省略"),
                "is_enabled": _boolean("enable：true=启用，false=禁用"),
                "patch": {
                    "type": "object",
                    "description": "patch：要合并的 settings 顶层键对象",
                    "additionalProperties": True,
                },
                "rolling_py": _string(
                    "write_rolling：rolling.py 全文（须含 rolling/windows）"
                ),
            },
            ["action", "key"],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="start_strategy_job",
        description=(
            "统一启动策略后台任务。job="
            "enumerate|price_factor|portfolio|simulate|"
            "attribute_enumerate|attribute_price|attribute_portfolio|"
            "rolling|scan。"
            "须已启用且校验通过；区间用 settings，不要传年数或股票数量。"
            "任务完成前不要给结果数字；强制重跑传 ignore_cache=true（scan 除外）。"
        ),
        parameters=_object(
            {
                "key": _string("已存在的策略目录名，例如 macd_cross"),
                "job": _string(
                    "enumerate | price_factor | portfolio | simulate | "
                    "attribute_enumerate | attribute_price | attribute_portfolio | "
                    "rolling | scan"
                ),
                "ignore_cache": _boolean("true=忽略缓存强制重跑；默认 false（scan 忽略）"),
            },
            ["key", "job"],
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
            "导出策略交流包为 zip，写入 userspace/extension/agent/exports/。"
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
            "path 须在 strategies/、extension/ 或 modules/ 下。"
        ),
        parameters=_object(
            {
                "path": _string(
                    "相对 userspace，如 extension/agent/exports/xxx.zip"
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
            "data_ext 要写入某个 custom 模块时用本工具选 module；默认写 extension/。可选 enabled_only。"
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
            {"name": _string("模块名")},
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
                "name": _string("模块名"),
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
        name="read_report",
        description=(
            "统一读取策略/标签报告。"
            "kind=execution|attribution|rolling|scan|tag|entity|sim_series。"
            "execution：单层 layer 或 layers=[\"enum\",\"price\"]；"
            "attribution 须 layer；entity 须 stock_id；"
            "不要编造摘要里没有的数字。"
        ),
        parameters=_object(
            {
                "kind": _string(
                    "execution | attribution | rolling | scan | tag | "
                    "entity | sim_series"
                ),
                "key": _string("策略或标签 meta.key / 相对路径"),
                "layer": _string("enum / price / portfolio（execution/attribution/entity）"),
                "layers": {
                    "type": "array",
                    "description": "execution 多层一次读，如 [\"enum\",\"price\"]",
                    "items": {"type": "string"},
                },
                "version_id": _string("可选版本号"),
                "group_id": _string("归因组号；省略则最新一组"),
                "date": _string("扫描日 YYYYMMDD；省略则最新一天"),
                "stock_id": _string("entity 必填，例如 600519.SH"),
                "metric": _string("sim_series：equity 或 cum_exit_roi"),
                "entity_id": _string("sim_series price 层实体 id"),
                "start_date": _string("sim_series 可选起点"),
                "end_date": _string("sim_series 可选终点"),
                "max_points": _integer("sim_series 降采样点数"),
            },
            ["kind", "key"],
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
            "读取当前挂载的市场规则，返回手续费费率、涨跌停幅度、手数。"
            "用户问默认交易规则或这些数字具体是多少时用这个，不要改去搜文档。"
            "不切换进程挂载；省略 market_id 则用默认市场。"
        ),
        parameters=_object(
            {"market_id": _string("可选，如 china_a_stock / us_stock（list_markets）")},
            [],
        ),
        implemented=True,
    ),
    ToolSpec(
        name="tag_ops",
        description=(
            "统一标签操作。"
            "action=create 从空模板新建；write 覆盖 tag/settings；"
            "validate 加载校验（未通过勿 start）；enable 改 is_enabled；"
            "start 启动计算并立刻返回（区间用 settings；完成前不要报写入条数）。"
        ),
        parameters=_object(
            {
                "action": _string("create | write | validate | enable | start"),
                "key": _string(
                    "标签相对路径或 meta.key；create 时同时作目录名（叶名写入 meta.key）"
                ),
                "tag_py": _string("write：tag.py 全文，可省略"),
                "settings_py": _string("write：settings.py 全文，可省略"),
                "is_enabled": _boolean("enable：true=启用，false=禁用"),
            },
            ["action", "key"],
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
        name="data_ext_ops",
        description=(
            "统一 data_ext 写作。"
            "resource=table|data_source|data_contract；"
            "action=create|write|validate|register|ensure（ensure 仅 table；register 仅 source/contract）。"
            "table create 另传 kind=data|map|…；默认写 extension/，指定 module 时写入该 custom 模块。"
            "list/describe 仍用专用只读工具。"
        ),
        parameters=_object(
            {
                "resource": _string("table | data_source | data_contract"),
                "action": _string(
                    "create | write | validate | register | ensure"
                ),
                "key": _string("目录相对路径或 mapping 扁平 key"),
                "module": _string("create：可选 custom 模块名；省略则写 extension/"),
                "kind": _string("table create：data（默认）/ map / cache / tmp / meta"),
                "table_name": _string("table create：可选 schema.name"),
                "schema_py": _string("table write"),
                "model_py": _string("table write"),
                "hooks_class_name": _string("data_source create：可选类名"),
                "handler_py": _string("data_source write"),
                "settings_py": _string("data_source write"),
                "handler": _string("data_source register：模块.类名"),
                "is_enabled": _boolean("data_source register：默认 true"),
                "depends_on": _array(
                    _string("依赖 mapping key"),
                    "data_source register：依赖列表",
                ),
                "weight": _integer("data_source register：越大越先"),
                "data_key": _string("contract create/register：点分键"),
                "const_name": _string("contract create/register：USER_DATA_KEY 常量名"),
                "contract_type": _string("contract create：time_series 或 non_time_series"),
                "scope": _string("contract create：global 或 per_entity"),
                "list_data_key": _string("contract create：per_entity 时必填"),
                "display_name": _string("contract create：展示名"),
                "declaration_py": _string("contract write"),
                "contract_py": _string("contract write"),
                "issued_py": _string("contract write"),
                "reload": _boolean("contract validate：默认 true"),
            },
            ["resource", "action"],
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
        name="series_ops",
        description=(
            "统一序列关系场景操作。"
            "action=create 建骨架；write 覆盖 settings；validate 校验；"
            "run 同步跑批写 results/。list/describe 仍用专用只读工具。"
        ),
        parameters=_object(
            {
                "action": _string("create | write | validate | run"),
                "key": _string("场景目录相对路径或 meta.key"),
                "display_name": _string("create：展示名，可省略"),
                "settings_py": _string("write：settings.py 全文"),
            },
            ["action", "key"],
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
        name="post_process_ops",
        description=(
            "统一后处理操作。"
            "resource=adapter：create|write|validate；"
            "resource=processor：create|write|validate|enable；"
            "resource=control：set_run|get_run|run（工作区总开关 / 显式试跑）。"
            "list/describe 仍用专用只读工具。"
        ),
        parameters=_object(
            {
                "resource": _string("adapter | processor | control"),
                "action": _string(
                    "create | write | validate | enable | set_run | get_run | run"
                ),
                "name": _string("adapter：目录名"),
                "module": _string("create：可选 custom 模块名；省略则写 extension/"),
                "display_name": _string("adapter create：展示名"),
                "adapter_py": _string("adapter write"),
                "settings_py": _string("adapter write"),
                "key": _string("processor：方案 key"),
                "adapter_name": _string("processor create：预挂 adapter"),
                "is_enabled": _boolean("processor create/enable"),
                "json_body": _string("processor write：post_processor.json 全文"),
                "enabled": _boolean("control set_run：工作区总开关"),
                "processor_key": _string("control run：方案 key"),
                "strategy_key": _string("control run：策略 key"),
                "date": _string("control run：可选扫描日"),
                "limit": _integer("control run：机会条数上限"),
            },
            ["resource", "action"],
        ),
        implemented=True,
    ),
)


def _builtin_names() -> frozenset[str]:
    return frozenset(spec.name for spec in _TOOLS)


def _userspace_specs() -> List[ToolSpec]:
    from core.modules.agent.core.infra.userspace.tools import list_userspace_tool_specs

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
