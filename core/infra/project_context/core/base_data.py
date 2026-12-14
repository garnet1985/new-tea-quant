"""框架能否开工：本地有没有日 K。"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

NO_BASE_DATA = "本地没有日 K 线，扫描和回测都无法进行。"


def has_base_data() -> bool:
    """至少有一根日 K 才算有基础数据。读不到表时视为没有。"""
    try:
        from core.modules.strategy.core.helpers.kline_contract import load_kline_latest_date

        return bool(load_kline_latest_date("daily"))
    except Exception:
        logger.debug("has_base_data failed", exc_info=True)
        return False
