#!/usr/bin/env python3
"""涨跌幅限制服务（Amplitude Limit Service）。"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class AmplitudeLimitEntry:
    """涨跌幅规则条目（针对特定股票）。"""

    entry_key: str  # 规则键
    matching: Dict[str, Any]  # 匹配配置
    ratio: float  # 涨跌幅比例
    risk_ratios: Dict[str, float] = field(default_factory=dict)  # 风险标签涨跌幅
    effective_from: str = ""
    effective_until: str = ""


class AmplitudeLimitService:
    """涨跌幅限制服务。

    为所有公有方法提供涨跌幅计算功能。
    """

    @staticmethod
    def parse_entries(config: Dict[str, Any], default_ratio: float) -> List[AmplitudeLimitEntry]:
        """解析涨跌幅规则条目。

        Args:
            config: 配置字典
            default_ratio: 默认涨跌幅比例

        Returns:
            涨跌幅规则条目列表
        """
        from .matching_service import MatchingService

        entries: List[AmplitudeLimitEntry] = []
        for item in config.get("rules") or []:
            if not isinstance(item, dict):
                continue

            matching = item.get("matching")
            if not isinstance(matching, dict):
                continue

            try:
                ratio = float(item.get("ratio", default_ratio))
            except (TypeError, ValueError):
                ratio = default_ratio

            from core.modules.market_rules.core.services.effective_period import norm_ymd

            entries.append(
                AmplitudeLimitEntry(
                    entry_key=str(item.get("key") or "").strip(),
                    matching=matching,
                    ratio=ratio,
                    risk_ratios=AmplitudeLimitService.parse_risk_ratios(item.get("risk")),
                    effective_from=norm_ymd(item.get("effective_from")),
                    effective_until=norm_ymd(item.get("effective_until")),
                )
            )

        # 更具体的 id_pattern / priority 优先
        entries.sort(key=lambda e: MatchingService.matching_rank(e.matching), reverse=True)
        return entries

    @staticmethod
    def parse_risk_ratios(risk_config: Any) -> Dict[str, float]:
        """解析风险标签涨跌幅配置"""
        if not isinstance(risk_config, dict):
            return {}

        result: Dict[str, float] = {}
        for tag, cfg in risk_config.items():
            if isinstance(cfg, dict):
                try:
                    result[tag] = float(cfg.get("ratio", 0.0))
                except (TypeError, ValueError):
                    pass

        return result

    @staticmethod
    def resolve_ratio(
        stock_id: str,
        status_tags: Optional[Sequence[str]],
        entries: List[AmplitudeLimitEntry],
        default_ratio: float,
        default_risk_ratios: Dict[str, float],
        *,
        as_of_date: str = "",
    ) -> float:
        """解析特定股票的涨跌幅比例。

        Args:
            stock_id: 股票ID
            status_tags: 状态标签
            entries: 涨跌幅规则条目列表
            default_ratio: 默认涨跌幅比例
            default_risk_ratios: 默认风险标签涨跌幅

        Returns:
            涨跌幅比例
        """
        from .matching_service import MatchingService
        from core.modules.market_rules.core.services.effective_period import effective_on

        # 查找匹配的规则条目（先按生效日，再按代码）
        matched_entry = None
        for entry in entries:
            if not effective_on(
                {
                    "effective_from": entry.effective_from,
                    "effective_until": entry.effective_until,
                },
                as_of_date,
            ):
                continue
            if MatchingService.match_stock_id(stock_id, entry.matching):
                matched_entry = entry
                break

        if matched_entry is not None:
            base_ratio = matched_entry.ratio
            risk_map = matched_entry.risk_ratios
        else:
            base_ratio = default_ratio
            risk_map = default_risk_ratios

        # 应用风险标签
        if status_tags:
            for tag in status_tags:
                if tag in risk_map:
                    return risk_map[tag]

        return base_ratio

    @staticmethod
    def compute_limit_prices(prev_close: float, ratio: float, price_decimals: int) -> Tuple[float, float]:
        """计算涨跌停价格。

        Args:
            prev_close: 前收盘价
            ratio: 涨跌幅比例
            price_decimals: 价格小数位数

        Returns:
            (涨停价, 跌停价)
        """
        if prev_close <= 0:
            return (0.0, 0.0)

        limit_up = round(prev_close * (1 + ratio), price_decimals)
        limit_down = round(prev_close * (1 - ratio), price_decimals)

        return (limit_up, limit_down)

    @staticmethod
    def is_within_limit(current_price: float, limit_up: float, limit_down: float) -> bool:
        """判断价格是否在涨跌幅范围内"""
        return limit_down <= current_price <= limit_up

    @staticmethod
    def limit_touch_eps(price_decimals: int) -> float:
        """贴涨/跌停比较容差：半个最小报价单位。"""
        decimals = max(int(price_decimals), 0)
        return 0.5 * (10.0 ** -decimals)

    @staticmethod
    def is_at_limit_up(
        price: float,
        limit_up: float,
        *,
        ratio: float,
        price_decimals: int,
    ) -> bool:
        """成交价是否视为涨停（贴涨停）。

        ``ratio <= 0``（无涨跌幅市场）恒为 False；无效输入也为 False。
        """
        if float(ratio or 0.0) <= 0:
            return False
        px = float(price or 0.0)
        up = float(limit_up or 0.0)
        if px <= 0 or up <= 0:
            return False
        eps = AmplitudeLimitService.limit_touch_eps(price_decimals)
        return px >= up - eps

    @staticmethod
    def is_one_word_limit_up(
        open_price: float,
        high: float,
        low: float,
        close: float,
        limit_up: float,
        *,
        ratio: float,
        price_decimals: int,
    ) -> bool:
        """OHLC 均贴涨停价 → 一字涨停（全日封死）。

        日线近似：开高低收都在涨停价容差内。普通收盘涨停但盘中有低于涨停的成交
        （low/open 明显低于涨停）不算一字，不据此判定无法买入。
        """
        if float(ratio or 0.0) <= 0:
            return False
        up = float(limit_up or 0.0)
        if up <= 0:
            return False
        ohlc = (
            float(open_price or 0.0),
            float(high or 0.0),
            float(low or 0.0),
            float(close or 0.0),
        )
        if any(px <= 0 for px in ohlc):
            return False
        eps = AmplitudeLimitService.limit_touch_eps(price_decimals)
        return all(abs(px - up) <= eps for px in ohlc)

    @staticmethod
    def is_at_limit_down(
        price: float,
        limit_down: float,
        *,
        ratio: float,
        price_decimals: int,
    ) -> bool:
        """成交价是否视为跌停（贴跌停）。

        ``ratio <= 0``（无涨跌幅市场）恒为 False；无效输入也为 False。
        """
        if float(ratio or 0.0) <= 0:
            return False
        px = float(price or 0.0)
        down = float(limit_down or 0.0)
        if px <= 0 or down <= 0:
            return False
        eps = AmplitudeLimitService.limit_touch_eps(price_decimals)
        return px <= down + eps

    @staticmethod
    def is_one_word_limit_down(
        open_price: float,
        high: float,
        low: float,
        close: float,
        limit_down: float,
        *,
        ratio: float,
        price_decimals: int,
    ) -> bool:
        """OHLC 均贴跌停价 → 一字跌停（全日封死）。

        日线近似：开高低收都在跌停价容差内。普通收盘跌停但盘中有高于跌停的成交
        （high/open 明显高于跌停）不算一字，不据此判定无法卖出。
        """
        if float(ratio or 0.0) <= 0:
            return False
        down = float(limit_down or 0.0)
        if down <= 0:
            return False
        ohlc = (
            float(open_price or 0.0),
            float(high or 0.0),
            float(low or 0.0),
            float(close or 0.0),
        )
        if any(px <= 0 for px in ohlc):
            return False
        eps = AmplitudeLimitService.limit_touch_eps(price_decimals)
        return all(abs(px - down) <= eps for px in ohlc)


__all__ = ["AmplitudeLimitService", "AmplitudeLimitEntry"]
