"""Strategy 跨模块公开契约（hooks + 共享数据类型 / 运行时协作面 re-export）。

本文件:
- StrategyHooks / StrategyContext / Records / Series / CalendarSlice / Opportunities: 用户策略 hook 契约
- Opportunity / Investment: 引擎共享数据类
- AsOfSlice / JobBundleLoader: tag / BE 数据装载协作面（勿 deep-import）
  边界: 仅类型与协作类导出；编排实现仍在 core/
  进度落盘：跨模块用 ``infra.progress.Progress.channel``，不经本 contracts

注意：``StrategyInfo`` 此处是 **hook 上下文**里的轻量身份（key/path），
与 discovery 层 ``discovered_strategy.StrategyInfo``（目录元数据）同名不同型；
目录查询请用 ``Strategy.find`` / ``list_strategy_infos``，勿混用。
"""

from __future__ import annotations

from core.modules.strategy.core.engines.shared.data_class import (
    Investment,
    Opportunity,
)
from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice
from core.modules.strategy.core.engines.shared.services.strategy_settings import (
    AssumptionTemplate,
    KNOWN_SAMPLING_STRATEGIES,
    StatusTagPolicy,
    StrategySettings,
    VALID_ALLOCATION_MODES,
)
from core.modules.strategy.core.hooks.base import StrategyHooks
from core.modules.strategy.core.enums import SimulateKind, WorkbenchStep
from core.modules.strategy.core.helpers.version_id import WorkbenchVersionId
from core.modules.strategy.core.hooks.hook_params import (
    CalendarSlice,
    Opportunities,
    Records,
    Series,
    StrategyContext,
    StrategyInfo,
)
from core.modules.strategy.core.services.entity_loader.job_bundle_loader import (
    JobBundleLoader,
)

__all__ = [
    "AsOfSlice",
    "AssumptionTemplate",
    "CalendarSlice",
    "Investment",
    "JobBundleLoader",
    "KNOWN_SAMPLING_STRATEGIES",
    "Opportunities",
    "Opportunity",
    "Records",
    "Series",
    "SimulateKind",
    "StatusTagPolicy",
    "StrategyContext",
    "StrategyHooks",
    "StrategyInfo",
    "StrategySettings",
    "VALID_ALLOCATION_MODES",
    "WorkbenchStep",
    "WorkbenchVersionId",
]
