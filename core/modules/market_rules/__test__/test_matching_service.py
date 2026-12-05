#!/usr/bin/env python3
"""MatchingService：id_pattern 正则。"""

from __future__ import annotations

from core.modules.market_rules.core.services.matching_service import MatchingService


def test_id_pattern_prefix_and_alternation() -> None:
    assert MatchingService.match_stock_id(
        "688001.SH", {"description": "科创", "id_pattern": "^688"}
    )
    assert MatchingService.match_stock_id(
        "300750.SZ", {"id_pattern": "^(300|301)"}
    )
    assert MatchingService.match_stock_id(
        "301000.SZ", {"id_pattern": "^(300|301)"}
    )
    assert not MatchingService.match_stock_id(
        "600000.SH", {"id_pattern": "^688"}
    )


def test_id_pattern_full_symbol() -> None:
    assert MatchingService.match_stock_id(
        "0700.HK", {"description": "港股后缀", "id_pattern": r"\.HK$"}
    )
    assert not MatchingService.match_stock_id(
        "0700.HK", {"id_pattern": r"\.US$"}
    )


def test_invalid_pattern_no_match() -> None:
    assert not MatchingService.match_stock_id(
        "688001.SH", {"id_pattern": "(unclosed"}
    )


def test_matching_rank_priority() -> None:
    assert MatchingService.matching_rank({"id_pattern": "^688", "priority": 10}) == 10
    assert MatchingService.matching_rank({"id_pattern": "^688"}) == len("^688")
