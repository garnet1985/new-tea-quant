"""Dashboard public types."""

from __future__ import annotations

from typing import TypedDict


class StockRow(TypedDict):
    id: str
    name: str
    market: str
    market_label: str
    industry: str
    area: str
    board: str
    last_date: str
    list_status: str


class PeriodRow(TypedDict):
    term: str
    data_key: str
    label: str


class FinanceField(TypedDict):
    key: str
    label: str
    unit: str
    group: str
