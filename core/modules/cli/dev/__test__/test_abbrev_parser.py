"""Unit tests for dev CLI abbrev expansion and parser."""

from __future__ import annotations

import pytest

from core.modules.cli.dev.abbrev import DevAbbrev
from core.modules.cli.dev.parser import DevParser

pytestmark = pytest.mark.force_run


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ([], ["version"]),
        (["-v"], ["version"]),
        (["--version"], ["version"]),
        (["ui"], ["ui"]),
        (["uk"], ["ui_kill"]),
        (["csc"], ["clear_strategy_cache"]),
        (["cgc"], ["clear_global_cache"]),
        (["fb"], ["fed_build"]),
        (["ssp", "500"], ["sample_stock_pool", "500"]),
        (["p", "-core_v0.3.2"], ["pack", "--version", "0.3.2"]),
        (["pack", "--version", "1.2.3"], ["pack", "--version", "1.2.3"]),
        (["ui", "--kill-first"], ["ui", "--kill-first"]),
        (["at", "推荐一支股票", "--regex"], ["agent_try", "推荐一支股票", "--regex"]),
    ],
)
def test_expand_argv(raw: list[str], expected: list[str]) -> None:
    assert DevAbbrev.expand_argv(raw) == expected


def test_parse_default_version() -> None:
    args = DevParser.parse_args([])
    assert args.command == "version"


def test_parse_dash_v() -> None:
    args = DevParser.parse_args(["-v"])
    assert args.command == "version"


def test_parse_csc() -> None:
    args = DevParser.parse_args(["csc"])
    assert args.command == "clear_strategy_cache"


def test_parse_fb() -> None:
    args = DevParser.parse_args(["fb"])
    assert args.command == "fed_build"
    assert args.handler is not None


def test_parse_pack_core_version() -> None:
    args = DevParser.parse_args(["p", "-core_v0.3.2"])
    assert args.command == "pack"
    assert args.version == "0.3.2"


def test_parse_ssp_count() -> None:
    args = DevParser.parse_args(["ssp", "500"])
    assert args.command == "sample_stock_pool"
    assert args.count == 500


def test_parse_agent_try() -> None:
    args = DevParser.parse_args(["at", "推荐一支股票", "--regex", "--clear"])
    assert args.command == "agent_try"
    assert args.message == "推荐一支股票"
    assert args.regex is True
    assert args.clear is True
    assert args.session == "devcli_at"
    assert args.handler is not None


def test_parse_agent_try_provider() -> None:
    args = DevParser.parse_args(["at", "你好", "--provider", "deepseek"])
    assert args.command == "agent_try"
    assert args.provider == "deepseek"
    assert args.regex is False


def test_is_help_argv() -> None:
    assert DevAbbrev.is_help_argv(["-h"]) is True
    assert DevAbbrev.is_help_argv([]) is False
