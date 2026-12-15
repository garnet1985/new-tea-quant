"""``settings.data`` — base/required 数据声明校验。

本文件:
- DataSettings: base_data_key、required、stock_list_filter 声明结构与校验
  边界: 负责 data section 校验；不负责 Contract 加载（StrategyDataResolver / loaders）
  股票池维度查询由 SampleListResolver 调用 DataManager.stock.list.filter_ids
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set

from .settings_base import SettingsBase
from .validation_report import ValidationReport

# 与 DataManager.stock.list.filter_ids 维度名对齐（结构校验用；查询仍走 DM）
_STOCK_LIST_FILTER_DIMS = frozenset(
    {"area", "industry", "board", "market", "list_status"}
)


@dataclass
class DataSettings(SettingsBase):
    """``settings.data`` — base K 线 + required 附加数据源。"""

    raw_settings: Dict[str, Any]

    @property
    def data(self) -> Dict[str, Any]:
        return SettingsBase.ensure_dict_block(self.raw_settings, "data")

    @property
    def base(self) -> Dict[str, Any]:
        block = self.data.get("base")
        return dict(block) if isinstance(block, dict) else {}

    @property
    def base_data_key(self) -> str:
        return self.normalize_base(self.base)["data_key"]

    @property
    def min_required_records(self) -> int:
        try:
            return max(int(self.data.get("min_required_records") or 0), 0)
        except (TypeError, ValueError):
            return 0

    def history_need_records(self) -> int:
        """运行时 ``W_need``：声明回望的 max；不写回 settings、不进指纹派生字段。"""
        return self.derive_history_need(self.raw_settings)

    @classmethod
    def derive_history_need(cls, raw_settings: Mapping[str, Any]) -> int:
        """``max(min_required, history_lookback, core.lookback_*, 指标 length/…)``。

        仅从已进 ``execute_fp`` 的 ``data`` / ``core`` 读；返回 0 表示调用方再用默认。
        """
        if not isinstance(raw_settings, Mapping):
            return 0
        data = raw_settings.get("data")
        data = data if isinstance(data, Mapping) else {}
        core = raw_settings.get("core")
        core = core if isinstance(core, Mapping) else {}

        values: List[int] = []
        cls._append_positive_int(values, data.get("min_required_records"))
        cls._append_positive_int(values, data.get("history_lookback"))

        for key, raw in core.items():
            name = str(key or "")
            if name == "min_required_records" or "lookback" in name:
                cls._append_positive_int(values, raw)

        blocks: List[Any] = [data.get("base")]
        required = data.get("required")
        if isinstance(required, list):
            blocks.extend(required)
        for block in blocks:
            if isinstance(block, Mapping):
                values.extend(cls.indicator_lookback_lengths(block.get("indicators")))

        return max(values) if values else 0

    @classmethod
    def indicator_lookback_lengths(cls, indicators: Any) -> List[int]:
        """从 ``indicators`` 声明收集正整数窗长（``length`` / ``fast`` / ``slow`` / …）。"""
        if not isinstance(indicators, Mapping):
            return []
        out: List[int] = []
        for _name, specs in indicators.items():
            items: Sequence[Any]
            if isinstance(specs, Mapping):
                items = (specs,)
            elif isinstance(specs, Sequence) and not isinstance(specs, (str, bytes)):
                items = specs
            else:
                continue
            for spec in items:
                if not isinstance(spec, Mapping):
                    continue
                for key in ("length", "window", "fast", "slow", "signal"):
                    if key in spec:
                        cls._append_positive_int(out, spec.get(key))
        return out

    @staticmethod
    def _append_positive_int(out: List[int], raw: Any) -> None:
        try:
            n = int(raw)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return
        if n > 0:
            out.append(n)

    @property
    def stock_list_filter(self) -> Dict[str, Any]:
        """原始 ``data.stock_list_filter`` 块；省略时 ``{}``。"""
        block = self.data.get("stock_list_filter")
        return dict(block) if isinstance(block, dict) else {}

    def listed_during_backtest(self) -> bool:
        """``stock_list_filter.period = pit``：只要回测区间里曾经上市，而不是今天的在市状态。"""
        block = self.stock_list_filter
        return str(block.get("period") or "").strip().lower() == "pit"

    def normalized_stock_list_filter(self) -> Optional[Dict[str, Dict[str, List[Any]]]]:
        """规范化后的 include/exclude；无约束时返回 ``None``。"""
        try:
            return self.normalize_stock_list_filter(self.data.get("stock_list_filter"))
        except ValueError:
            return None

    def apply_defaults(self) -> None:
        if "data" not in self.raw_settings or not isinstance(self.raw_settings["data"], dict):
            self.raw_settings["data"] = {}
        data = self.raw_settings["data"]
        if "base" not in data or not isinstance(data.get("base"), dict):
            data["base"] = {
                "data_key": "stock.kline.daily",
                "params": {},
                "indicators": {},
            }
        base = data["base"]
        if not str(base.get("data_key") or "").strip():
            base["data_key"] = "stock.kline.daily"
        if "params" not in base or not isinstance(base.get("params"), dict):
            base["params"] = {}
        if "indicators" not in base or not isinstance(base.get("indicators"), dict):
            base["indicators"] = {}
        if "required" not in data or not isinstance(data.get("required"), list):
            data["required"] = []
        if "min_required_records" not in data:
            data["min_required_records"] = 100
        # stock_list_filter 可整段省略；不强制写入

    def validate(self) -> ValidationReport:
        report = SettingsBase.new_validation()
        self.apply_defaults()

        if not isinstance(self.raw_settings.get("data"), dict):
            SettingsBase.add_critical(
                report,
                "data",
                "data must be dict",
                suggested_fix="Set data to {}",
            )
            return report

        try:
            self.normalize_base(self.base)
        except ValueError as exc:
            SettingsBase.add_critical(report, "data.base", str(exc))

        required = self.data.get("required")
        if required is not None and not isinstance(required, list):
            SettingsBase.add_critical(
                report,
                "data.required",
                "data.required must be list",
            )

        if "stock_list_filter" in self.data:
            try:
                self.normalize_stock_list_filter(self.data.get("stock_list_filter"))
            except ValueError as exc:
                SettingsBase.add_critical(
                    report,
                    "data.stock_list_filter",
                    str(exc),
                    suggested_fix=(
                        "Use include/exclude dicts with dims: "
                        + ", ".join(sorted(_STOCK_LIST_FILTER_DIMS))
                    ),
                )

        if report.is_valid:
            try:
                self.issue_declarations()
            except ValueError as exc:
                SettingsBase.add_critical(report, "data", str(exc))

        return report

    @classmethod
    def normalize_stock_list_filter(
        cls, raw: Any
    ) -> Optional[Dict[str, Dict[str, List[Any]]]]:
        """校验并规范化 ``stock_list_filter``。

        返回 ``{"include": {...}, "exclude": {...}}``；两侧皆空时返回 ``None``。
        """
        if raw is None:
            return None
        if not isinstance(raw, dict):
            raise ValueError("data.stock_list_filter 须为 dict")
        if not raw:
            return None
        unknown = set(raw) - {"include", "exclude", "period"}
        if unknown:
            raise ValueError(
                "data.stock_list_filter 仅允许 include/exclude/period，多余键: "
                + ", ".join(sorted(str(k) for k in unknown))
            )
        period = str(raw.get("period") or "").strip().lower()
        if period and period != "pit":
            raise ValueError(
                "data.stock_list_filter.period 只允许 pit（回测区间内曾上市）"
            )
        include = cls._normalize_filter_side(raw.get("include"), side="include")
        exclude = cls._normalize_filter_side(raw.get("exclude"), side="exclude")
        if not include and not exclude:
            return None
        return {"include": include, "exclude": exclude}

    @classmethod
    def _normalize_filter_side(
        cls,
        raw: Any,
        *,
        side: str,
    ) -> Dict[str, List[Any]]:
        if raw is None:
            return {}
        if not isinstance(raw, Mapping):
            raise ValueError(f"data.stock_list_filter.{side} 须为 dict")
        out: Dict[str, List[Any]] = {}
        for key, values in raw.items():
            dim = str(key or "").strip()
            if not dim:
                continue
            if dim not in _STOCK_LIST_FILTER_DIMS:
                raise ValueError(
                    f"data.stock_list_filter 未知维度 {dim!r}；"
                    f"允许: {', '.join(sorted(_STOCK_LIST_FILTER_DIMS))}"
                )
            normalized = cls._normalize_filter_values(values, dim=dim, side=side)
            if normalized:
                out[dim] = normalized
        return out

    @staticmethod
    def _normalize_filter_values(
        values: Any,
        *,
        dim: str,
        side: str,
    ) -> List[Any]:
        if values is None:
            return []
        if isinstance(values, (str, int)):
            items: Iterable[Any] = (values,)
        elif isinstance(values, Sequence):
            items = values
        else:
            raise ValueError(
                f"data.stock_list_filter.{side}.{dim} 须为 list 或标量"
            )
        out: List[Any] = []
        seen: Set[str] = set()
        for item in items:
            if item is None:
                continue
            if isinstance(item, int):
                key = str(item)
                if key in seen:
                    continue
                seen.add(key)
                out.append(item)
                continue
            text = str(item).strip()
            if not text or text in seen:
                continue
            seen.add(text)
            out.append(text)
        return out

    @classmethod
    def normalize_indicators(cls, raw: Any) -> Dict[str, Any]:
        if raw is None:
            return {}
        if not isinstance(raw, dict):
            raise ValueError("indicators 须为 dict")
        from core.modules.indicator import field_naming

        out = deepcopy(raw)
        field_naming.validate_indicators_config(out)
        return out

    def normalize_base(self, block: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(block, dict):
            raise ValueError("data.base 须为 dict")
        data_key = str(block.get("data_key") or "").strip()
        if not data_key:
            raise ValueError("data.base 缺少 data_key")
        return {
            "data_key": data_key,
            "params": self._params(block.get("params")),
            "indicators": self.normalize_indicators(block.get("indicators")),
        }

    def normalize_declaration_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(item, dict):
            raise ValueError("data.required 条目须为 dict")
        data_key = str(item.get("data_key") or "").strip()
        if not data_key:
            raise ValueError("data.required 条目缺少 data_key")
        return {
            "data_key": data_key,
            "params": self._params(item.get("params")),
            "indicators": self.normalize_indicators(item.get("indicators")),
        }

    @staticmethod
    def _params(raw: Any) -> Dict[str, Any]:
        return dict(raw) if isinstance(raw, dict) else {}

    @staticmethod
    def storage_key_for(data_key: Any, *, is_base: bool) -> str:
        key = str(data_key)
        return "base" if is_base else key

    def issue_declarations(self) -> List[Dict[str, Any]]:
        decls: List[Dict[str, Any]] = [self.normalize_base(self.base)]
        seen = {decls[0]["data_key"]}
        for raw in self.data.get("required") or []:
            item = self.normalize_declaration_item(raw)
            data_key = item["data_key"]
            if data_key in seen:
                raise ValueError(f"duplicate data_key: {data_key}")
            seen.add(data_key)
            decls.append(item)
        return decls

    def to_dict(self) -> Dict[str, Any]:
        self.apply_defaults()
        return deepcopy(self.data)


__all__ = ["DataSettings"]
