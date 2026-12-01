#!/usr/bin/env python3
"""整手规则服务（Lot Size Service）。"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class LotSizeEntry:
    """整手规则条目（针对特定股票）。"""

    entry_key: str  # 规则键（如 "ke_chuang_ban"）
    matching: Dict[str, Any]  # 匹配配置
    min_lot: int  # 最小买入单位
    lot_step: int  # 每手步长


@dataclass(frozen=True)
class LotSizeResolved:
    """解析后的整手规则。"""

    min_lot: int
    lot_step: int
    board_entry_key: str = "default"


class LotSizeService:
    """整手规则服务。

    为所有公有方法提供整手规则计算功能。
    """

    @staticmethod
    def parse_entries(config: Dict[str, Any], default_min_lot: int, default_lot_step: int) -> List[LotSizeEntry]:
        """解析整手规则条目。

        Args:
            config: 配置字典
            default_min_lot: 默认最小买入单位
            default_lot_step: 默认每手步长

        Returns:
            整手规则条目列表
        """
        from .matching_service import MatchingService

        entries: List[LotSizeEntry] = []
        for item in config.get("rules") or []:
            if not isinstance(item, dict):
                continue

            matching = item.get("matching")
            if not isinstance(matching, dict):
                continue

            try:
                min_lot = max(int(item.get("min_lot", default_min_lot)), 1)
            except (TypeError, ValueError):
                min_lot = default_min_lot

            try:
                lot_step = max(int(item.get("lot_step", default_lot_step)), 1)
            except (TypeError, ValueError):
                lot_step = default_lot_step

            entries.append(
                LotSizeEntry(
                    entry_key=str(item.get("key") or "").strip(),
                    matching=matching,
                    min_lot=min_lot,
                    lot_step=lot_step,
                )
            )

        # 更具体的 id_pattern / priority 优先
        entries.sort(key=lambda e: MatchingService.matching_rank(e.matching), reverse=True)
        return entries

    @staticmethod
    def resolve(stock_id: Optional[str], entries: List[LotSizeEntry], default_min_lot: int, default_lot_step: int) -> LotSizeResolved:
        """解析特定股票的整手规则。

        Args:
            stock_id: 股票ID（可选）
            entries: 整手规则条目列表
            default_min_lot: 默认最小买入单位
            default_lot_step: 默认每手步长

        Returns:
            LotSizeResolved实例
        """
        from .matching_service import MatchingService

        if stock_id is None:
            return LotSizeResolved(
                min_lot=default_min_lot,
                lot_step=default_lot_step,
                board_entry_key="default",
            )

        # 查找匹配的规则条目
        for entry in entries:
            if MatchingService.match_stock_id(stock_id, entry.matching):
                return LotSizeResolved(
                    min_lot=entry.min_lot,
                    lot_step=entry.lot_step,
                    board_entry_key=entry.entry_key,
                )

        return LotSizeResolved(
            min_lot=default_min_lot,
            lot_step=default_lot_step,
            board_entry_key="default",
        )

    @staticmethod
    def is_valid_quantity(quantity: int, resolved: LotSizeResolved) -> bool:
        """判断数量是否符合买入申报规则。"""
        if quantity < resolved.min_lot:
            return False

        if (quantity - resolved.min_lot) % resolved.lot_step != 0:
            return False

        return True

    @staticmethod
    def floor_quantity(target_quantity: int, resolved: LotSizeResolved) -> int:
        """符合买入申报规则的最大数量；不足一手返回 0。"""
        if target_quantity < resolved.min_lot:
            return 0

        extra = target_quantity - resolved.min_lot
        steps = extra // resolved.lot_step

        return resolved.min_lot + steps * resolved.lot_step

    @staticmethod
    def is_valid_sell_quantity(
        quantity: int,
        remaining: int,
        resolved: LotSizeResolved,
    ) -> bool:
        """判断卖出数量是否符合该市场申报规则。"""
        left = int(remaining)
        qty = int(quantity)
        if qty <= 0 or left <= 0 or qty > left:
            return False
        if left < resolved.min_lot:
            return qty == left
        return LotSizeService.is_valid_quantity(qty, resolved)

    @staticmethod
    def floor_sell_quantity(
        target_quantity: int,
        remaining: int,
        resolved: LotSizeResolved,
    ) -> int:
        """符合卖出申报规则的最大股数。

        持仓不足一手（或该板块最小卖出单位）：零股必须一次卖完。
        否则按 min_lot + n×lot_step 向下取整，不超过 remaining。
        """
        left = int(remaining)
        want = int(target_quantity)
        if left <= 0 or want <= 0:
            return 0
        want = min(want, left)
        if left < resolved.min_lot:
            return left
        return min(LotSizeService.floor_quantity(want, resolved), left)


__all__ = ["LotSizeService", "LotSizeEntry", "LotSizeResolved"]