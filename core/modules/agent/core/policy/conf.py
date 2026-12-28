"""Agent 可调配置：超时、步数、token、Provider 默认等。调试优先改这里。"""

from __future__ import annotations

from typing import Any, Dict, FrozenSet

# 再导出：大量代码从 conf.conf 取常量（SSOT 在 agent.constants）
from core.modules.agent.constants import (  # noqa: F401
    DEBUG_ENV,
    DEFAULT_SESSION_ID,
    DEV_OWN_DEFAULT_PROVIDER_ID,
    LAB_ENV,
    NAVIGATOR_MODE_ENV,
    OWN_KEYS_ENV,
    PRODUCT_PROVIDER_ID,
)

# --- Pipeline 步数 ---
# Worker 单轮模型调用硬顶（极端兜底，不是「小任务预算」）。正常任务应远低于此；
# 防死循环：同指纹 / 同工具名连击见下方；其余见 docs/backlog/agent_worker_limits/TODO.md。
PIPELINE_MAX_STEPS = 64
EXPLAIN_MAX_STEPS = 8  # wiki → 模块文档 → core 只读，允许多 1～2 步
# 同一 tool+arguments 连续超过该次数 → 停（含即将执行的这一次决策，不再调用工具）
WORKER_REPEAT_TOOL_LIMIT = 2
# 同一工具名（参数可变）连续超过该次数 → 停，挡住 list_dir/read_file 换路径空转
WORKER_REPEAT_TOOL_NAME_LIMIT = 3
# read_file / list_dir / search_files 连续探路（即使参数不同）上限；超了直接停，免空耗猫粮
WORKER_PROBE_STREAK_LIMIT = 3
# empty_reply / no_permission / heal / 软换路 / already_done 等无进展步合计上限（宽总量下的严审查）
WORKER_NO_PROGRESS_LIMIT = 3
# 同一 bubble 内对运行中作业（read_report 返回 running/pending/queued）的轮询上限；
# 超过则不再紧循环打点，交还话筒（挂 pending，用户回「执行」按 stage 断点续读）
WORKER_RUNNING_POLL_LIMIT = 2
# 注入给模型的「本轮已试」板最多保留条数
WORKER_TRIED_BOARD_MAX_ITEMS = 12

# --- 补全 ---
ASK_DEFAULT_MAX_TOKENS = 1024
ASK_TEMPERATURE = 0.2
EXPLAIN_ARCH_MAX_TOKENS = 1600
WORKER_MAX_TOKENS = 4096
WORKER_TIMEOUT_SECONDS = 120.0
# 自备 deepseek 时关闭 thinking，避免占满 max_tokens
WORKER_OWN_EXTRA_PROVIDER_ID = "deepseek"
WORKER_OWN_EXTRA_BODY: Dict[str, Any] = {"thinking": {"type": "disabled"}}

CLASSIFIER_MAX_TOKENS_HEAVY = 512
CLASSIFIER_MAX_TOKENS_LIGHT = 128
CLASSIFIER_TEMPERATURE = 0.0
CLASSIFIER_HEAVY_PROVIDER_IDS: FrozenSet[str] = frozenset({"deepseek", "ntq"})

# --- 工具等待 ---
TOOL_AWAIT_SECONDS = 45 * 60
TOOL_POLL_INTERVAL_SECONDS = 8

# --- Agent 一轮异步 + 心跳（UI 轮询，避免长同步 POST 被代理掐断）---
TURN_HEARTBEAT_SEC = 8
TURN_JOB_TTL_SEC = 30 * 60
TURN_MAX_IN_FLIGHT = 4

# --- 会话 / context 打包 ---
SESSION_RECENT_TURNS = 6  # session_history 默认条数；打包另见 VERBATIM / DIGEST
SESSION_VERBATIM_TURNS = 3
# Navigator 分流：带最近几轮原文（指代/纠错）。正确优先，计划卡不要截成开头。
NAV_RECENT_TURNS = 6
NAV_RECENT_REPLY_CHARS = 4000
SESSION_DIGEST_TURNS = 12
SESSION_DIGEST_USER_CHARS = 80
SESSION_DIGEST_REPLY_CHARS = 120
WORKING_KEEP_TOOL_PAIRS = 2  # C2：多步只留最近两对全文，更早变摘要
TOOL_RESULT_MSG_MAX_CHARS = 3500  # C2：单条工具观察硬顶（先瘦 JSON 再截）
TOOL_RESULT_FAT_FIELD_MAX_CHARS = 1200  # 单字段 content/text 等
TOOL_RESULT_LIST_MAX_ITEMS = 8  # opportunities/entries 等列表最多留几条
COMPACT_MSG_THRESHOLD = 28
COMPACT_CHAR_THRESHOLD = 60_000
COMPACT_SUMMARY_MAX_CHARS = 4_000
COMPACT_MAX_TOKENS = 800
# --- 模型 context 窗口（tokens，官方规格 SSOT；换模型时改这里）---
# 不每轮探测 API。官网真实路由 DeepSeek→MiniMax；下列 id 仅作预算别名（客户端 model 会被忽略）。
MODEL_CONTEXT_WINDOW_TOKENS: Dict[str, int] = {
    "deepseek-flash": 1_048_576,
    "MiniMax-M3.1-Flash": 1_048_576,
    "ntq-auto": 128_000,
    "ntq-navigate": 128_000,
    "ntq-work": 128_000,
    "glm-4-flash": 128_000,  # 旧别名，预算同 ntq-auto
}
LANE_NARROW_MODEL_ID = "ntq-auto"
LANE_WIDE_MODEL_ID = "deepseek-flash"
# 投影只用窗口的一小部分（产品软顶，远小于满窗）
PROJECTION_WINDOW_FRACTION_NARROW = 0.25  # 128K × 0.25
PROJECTION_WINDOW_FRACTION_WIDE = 0.09  # 1M × 0.09

# 字符≈token 的保守换算（偏紧，宁少勿满）
CHARS_PER_TOKEN_APPROX = 1


def projection_budget_chars_for_model(model_id: str, *, fraction: float) -> int:
    window = int(MODEL_CONTEXT_WINDOW_TOKENS.get(model_id) or 128_000)
    return max(2000, int(window * float(fraction) * CHARS_PER_TOKEN_APPROX))


PROJECTION_BUDGET_NARROW_CHARS = projection_budget_chars_for_model(
    LANE_NARROW_MODEL_ID, fraction=PROJECTION_WINDOW_FRACTION_NARROW
)
PROJECTION_BUDGET_WIDE_CHARS = projection_budget_chars_for_model(
    LANE_WIDE_MODEL_ID, fraction=PROJECTION_WINDOW_FRACTION_WIDE
)
# 门卫软顶：略高于窄车道预算，逼近则管控
PROJECTION_CHAR_SOFT_LIMIT = max(
    PROJECTION_BUDGET_NARROW_CHARS,
    int(PROJECTION_BUDGET_NARROW_CHARS * 1.25),
)
PROJECTION_LAYER_GLOBAL_MAX = 2_000
PROJECTION_LAYER_DIALOGUE_MAX = 800
PROJECTION_LAYER_TASK_MAX = 8_000
PROJECTION_LAYER_RECENT_MAX = 1_500
# compact 摘要本地 archive 配额
ARCHIVE_COMPACT_MAX_FILES = 20
ARCHIVE_COMPACT_MAX_BYTES = 2_000_000
SESSION_ARCHIVE_AFTER = 200
SESSION_KEEP_ACTIVE = 50

# --- 对话态记忆（M0）---
DIALOGUE_IDEA_MAX_CHARS = 240
DIALOGUE_PATTERN_MAX_CHARS = 64
DIALOGUE_MOTIVES: FrozenSet[str] = frozenset(
    {"pick", "decision", "guarantee", "story", "novice"}
)

# --- 任务记忆（M1）---
RECENT_TASK_CARD_LIMIT = 5
# 活的 pending：栈顶 1 件 + 架子。超出的收成最近任务里的一行。
LIVE_PENDING_MAX = 3
TASK_GOAL_MAX_CHARS = 200
TASK_ONE_LINER_MAX_CHARS = 400
TASK_STATUSES: FrozenSet[str] = frozenset(
    {
        "active",
        "blocked_confirm",
        "interrupted",  # task down：可从断点续
        "failed",  # task down：宜重启或澄清
        "done",
        "cancelled",
    }
)
# 策略管线 stage（task.stage）：跨 bubble 持久的执行进度。
# 只由 update_state_from_tool 按工具结果推进；write/patch 允许倒退（旧 validate 失效）。
TASK_STAGE_ORDER: tuple[str, ...] = (
    "",
    "planned",  # 计划已确认待执行
    "created",  # 目录已建
    "written",  # 文件已写（validate 前置态）
    "validated",  # validate 已过，待 start
    "running",  # 作业已启动
    "reported",  # 报告已读，待汇报/改进
)
TASK_STAGES: FrozenSet[str] = frozenset(TASK_STAGE_ORDER)
# resume 私有澄清最多轮数（跨 bubble）
RESUME_CLARIFY_MAX = 2

# --- 通用工具 ---
WEB_SEARCH_PROVIDER_ID = "deepseek"
WEB_SEARCH_URL = "https://api.deepseek.com/v1/tools/search"
WEB_SEARCH_TIMEOUT_SECONDS = 30.0
WEB_SEARCH_COUNT_DEFAULT = 5
WEB_SEARCH_COUNT_MAX = 10
READ_FILE_MAX_CHARS = 12_000  # C2：读文件默认上限（仍可用参数下调）
READ_URL_MAX_CHARS = 12_000
SEARCH_FILES_MAX_HITS = 40
SEARCH_FILES_MAX_LINE_CHARS = 200
# 知识相关性闸：wiki/index 命中分数低于此值不算「找到了」（防不相干材料当答案）。
# 由 retrieval 金标校准：正样本命中分 ≥12、负样本 ≤9，取中间值。
KNOWLEDGE_RELEVANCE_MIN_SCORE = 10
# explain 合成（decide 决策点：相关性判断 + 答案合成一次调用）
EXPLAIN_SYNTH_MAX_TOKENS = 900
EXPLAIN_SYNTH_TEMPERATURE = 0.2
# 目录选卡：3 个长 path 的 JSON + 余量，防截断后静默退词面
EXPLAIN_SELECT_MAX_TOKENS = 256
# wiki 检索 LLM 重排（默认开；仅命中数超阈值才触发，控成本；失败自动回退原序）
WIKI_RERANK_ENABLED = True
WIKI_RERANK_MIN_HITS = 6
WIKI_RERANK_CANDIDATES = 20
WIKI_RERANK_MAX_TOKENS = 200
TRADING_CALENDAR_RANGE_MAX_DAYS = 400
PYTHON_SNIPPET_MAX_CHARS = 4_000
PYTHON_SNIPPET_TIMEOUT_SECONDS = 2.0
PYTHON_SNIPPET_RESULT_MAX_CHARS = 4_000
PYTHON_SNIPPET_STDOUT_MAX_CHARS = 2_000

# --- 写盘 / 说明书摘录 ---
WRITE_PATH_LIMIT = 240
WRITE_STRATEGY_MAX_CHARS = 200_000
WRITE_STRATEGY_ALLOWED_FIELDS: FrozenSet[str] = frozenset(
    {"key", "strategy_py", "settings_py", "attribution_py"}
)
WRITE_STRATEGY_ROLLING_ALLOWED_FIELDS: FrozenSet[str] = frozenset(
    {"key", "rolling_py"}
)
WRITE_TAG_MAX_CHARS = 200_000
WRITE_TAG_ALLOWED_FIELDS: FrozenSet[str] = frozenset(
    {"key", "tag_py", "settings_py"}
)
WRITE_TABLE_MAX_CHARS = 200_000
WRITE_TABLE_ALLOWED_FIELDS: FrozenSet[str] = frozenset(
    {"key", "schema_py", "model_py"}
)
WRITE_DATA_SOURCE_MAX_CHARS = 200_000
WRITE_DATA_SOURCE_ALLOWED_FIELDS: FrozenSet[str] = frozenset(
    {"key", "handler_py", "settings_py"}
)
WRITE_DATA_CONTRACT_MAX_CHARS = 200_000
WRITE_DATA_CONTRACT_ALLOWED_FIELDS: FrozenSet[str] = frozenset(
    {"key", "declaration_py", "contract_py", "issued_py", "schema_py"}
)
WRITE_SERIES_RELATION_MAX_CHARS = 200_000
WRITE_SERIES_RELATION_ALLOWED_FIELDS: FrozenSet[str] = frozenset(
    {"key", "settings_py"}
)
WRITE_POST_PROCESS_ADAPTER_MAX_CHARS = 200_000
WRITE_POST_PROCESS_ADAPTER_ALLOWED_FIELDS: FrozenSet[str] = frozenset(
    {"name", "adapter_py", "settings_py"}
)
WRITE_POST_PROCESS_PROCESSOR_MAX_CHARS = 200_000
WRITE_POST_PROCESS_PROCESSOR_ALLOWED_FIELDS: FrozenSet[str] = frozenset(
    {"key", "json_body"}
)
DOCS_EXCERPT_MAX_CHARS = 12_000

# --- 模型输出卫生（占位回复视为无效）---
PLACEHOLDER_REPLIES: FrozenSet[str] = frozenset(
    {
        "给人看的话",
        "你的回答",
        "简明中文回答",
        "<简明中文回答>",
        "...",
        "…",
        "工具名",
    }
)

# --- 回复服务（templates/；与 ntq_knowledge wiki 分离）---
# scenario → 模版路径；命中规则在 reply/present.py（一 scenario 一模版）
PRESENTATION_SCENARIOS: Dict[str, str] = {
    "backtest_price": "templates/backtest_price.md",
    "backtest_enum": "templates/backtest_enum.md",
    "backtest_portfolio": "templates/backtest_portfolio.md",
    "backtest_scan": "templates/backtest_scan.md",
    "backtest_attribution": "templates/backtest_attribution.md",
}
PRESENT_MAX_TOKENS = 2048  # C3：呈现输出顶（解读够用，避免长文再扩）
PRESENT_TIMEOUT_SECONDS = 60.0
PRESENT_CONCLUSION_MAX_CHARS = 5000  # 入模工作结论硬顶
PRESENT_TEMPLATE_MAX_CHARS = 4500  # 入模模版硬顶（优先保留「输出骨架」）

# --- Userspace 本机覆盖（userspace/extension/agent/）---
USERSPACE_PROMPT_SNIPPET_MAX_CHARS = 2000
USERSPACE_PROMPT_LANES: FrozenSet[str] = frozenset(
    {"context", "worker", "explain", "present"}
)

# --- 产品设置页（偏好 / 默认 Provider）---
PREFERENCE_MAX_RULES = 40
PREFERENCE_MAX_CHARS = 200
# UI 补充说明写入的 prompt lane（只追加，冲突以产品红线为准）
SETTINGS_CONTEXT_PROMPT_LANE = "context"
