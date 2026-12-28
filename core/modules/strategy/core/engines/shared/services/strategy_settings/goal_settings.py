"""Goal settings (``settings.goal``)."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from core.modules.strategy.core.engines.shared.services.hfq_roi import HfqRoi

from .settings_base import SettingsBase
from .validation_report import ValidationReport

_ALLOWED_ACTIONS = frozenset({"set_protect_loss", "set_dynamic_loss"})


@dataclass(frozen=True)
class GoalStage:
    """单段止盈/止损。

    - 固定比例：``ratio`` 有值，``custom`` 为空
    - 自定义触发：``custom`` 非空，``ratio`` 为 None（由 hooks 判定）；须写 ``description``
    """

    ratio: Optional[float]
    name: str
    close_invest: bool
    exit_ratio: float  # 0~1；相对**初始总仓位**的绝对份额；0=不操作仓位；close_invest=True 时为 1.0
    actions: Tuple[str, ...] = ()
    custom: Optional[str] = None
    description: str = ""  # 给人看的说明；custom 段必填，显示在策略顶栏
    stage_id: str = ""


@dataclass(frozen=True)
class SideLossConfig:
    """``goal.protect_loss`` / ``goal.dynamic_loss``（单块，非 stages）。"""

    ratio: float
    close_invest: bool
    exit_ratio: float  # 相对初始总仓位；close_invest=True 时为 1.0
    name: str


@dataclass(frozen=True)
class ExpirationConfig:
    window_days: int
    mode: str  # natural_day | trading_day | open_day


@dataclass
class GoalSettings(SettingsBase):
    """``settings.goal`` — stop / take profit / expiration / protect / dynamic。

    档位在第一次读取时解析，并按原始块的内容缓存。``_evaluate_goals`` 每个 tick
    都会读这些属性；测试若就地改 ``raw_settings["goal"]``，内容变了会重新解析。
    """

    raw_settings: Dict[str, Any]
    _cache: Dict[str, Tuple[Any, Any]] = field(default_factory=dict, init=False, repr=False)

    @property
    def goal(self) -> Dict[str, Any]:
        block = self.raw_settings.get("goal")
        return dict(block) if isinstance(block, dict) else {}

    @property
    def stop_loss_stages(self) -> Tuple[GoalStage, ...]:
        return self._cached(
            "stop_loss",
            lambda: self._parse_stages(
                self._section_raw("stop_loss"),
                label="goal.stop_loss",
            ),
        )

    @property
    def take_profit_stages(self) -> Tuple[GoalStage, ...]:
        return self._cached(
            "take_profit",
            lambda: self._parse_stages(
                self._section_raw("take_profit"),
                label="goal.take_profit",
            ),
        )

    @property
    def stop_loss(self) -> Optional[GoalStage]:
        """第一档。完整列表见 ``stop_loss_stages``。"""
        stages = self.stop_loss_stages
        return stages[0] if stages else None

    @property
    def take_profit(self) -> Optional[GoalStage]:
        """第一档。完整列表见 ``take_profit_stages``。"""
        stages = self.take_profit_stages
        return stages[0] if stages else None

    @property
    def protect_loss(self) -> Optional[SideLossConfig]:
        return self._cached(
            "protect_loss",
            lambda: self._parse_side_loss(
                self._section_raw("protect_loss"),
                label="goal.protect_loss",
                default_name="protect_loss",
            ),
        )

    @property
    def dynamic_loss(self) -> Optional[SideLossConfig]:
        return self._cached(
            "dynamic_loss",
            lambda: self._parse_side_loss(
                self._section_raw("dynamic_loss"),
                label="goal.dynamic_loss",
                default_name="dynamic_loss",
            ),
        )

    @property
    def expiration(self) -> Optional[ExpirationConfig]:
        return self._cached(
            "expiration",
            lambda: self._parse_expiration(self._section_raw("expiration")),
        )

    def _section_raw(self, key: str) -> Any:
        block = self.raw_settings.get("goal")
        if not isinstance(block, dict):
            return None
        return block.get(key)

    def _section_token(self, key: str) -> Any:
        """原始块的值签名。就地改 ratio / stages 会换签名，从而丢掉缓存。"""
        raw = self._section_raw(key)
        if not isinstance(raw, dict):
            return id(raw)
        stages = raw.get("stages")
        if not isinstance(stages, list):
            return (
                id(raw),
                raw.get("ratio"),
                raw.get("fixed_window_in_days"),
                raw.get("mode"),
                raw.get("close_invest"),
                raw.get("exit_ratio"),
                raw.get("name"),
            )
        bits = []
        for item in stages:
            if not isinstance(item, dict):
                bits.append(id(item))
                continue
            actions = item.get("actions")
            bits.append(
                (
                    item.get("ratio"),
                    item.get("custom"),
                    item.get("exit_ratio"),
                    item.get("close_invest"),
                    tuple(actions) if isinstance(actions, list) else actions,
                    item.get("name"),
                    item.get("id"),
                    item.get("description"),
                )
            )
        return (id(raw), tuple(bits))

    def _cached(self, key: str, build: Callable[[], Any]) -> Any:
        token = self._section_token(key)
        hit = self._cache.get(key)
        if hit is not None and hit[0] == token:
            return hit[1]
        value = build()
        self._cache[key] = (token, value)
        return value

    def apply_defaults(self) -> None:
        if "goal" not in self.raw_settings or not isinstance(
            self.raw_settings["goal"], dict
        ):
            self.raw_settings["goal"] = {}

    def validate(self) -> ValidationReport:
        report = SettingsBase.new_validation()
        self.apply_defaults()

        raw_goal = self.raw_settings.get("goal")
        if raw_goal is not None and not isinstance(raw_goal, dict):
            SettingsBase.add_critical(
                report,
                "goal",
                "goal must be dict",
                suggested_fix="Set goal to {}",
            )
            return report

        for key, prop_name in (
            ("stop_loss", "stop_loss_stages"),
            ("take_profit", "take_profit_stages"),
            ("protect_loss", "protect_loss"),
            ("dynamic_loss", "dynamic_loss"),
            ("expiration", "expiration"),
        ):
            if self.goal.get(key) is None:
                continue
            try:
                getattr(self, prop_name)
            except ValueError as exc:
                SettingsBase.add_critical(report, f"goal.{key}", str(exc))

        return report

    @staticmethod
    def _to_stage_name(*, label: str, ratio: float) -> str:
        pct = abs(ratio) * 100
        if "take_profit" in label or ratio > 0:
            return f"win{pct:g}%"
        if ratio < 0:
            return f"loss{pct:g}%"
        return f"level{pct:g}%"

    @classmethod
    def _parse_expiration(cls, block: Any) -> Optional[ExpirationConfig]:
        if block is None:
            return None
        if not isinstance(block, dict):
            raise ValueError("goal.expiration 须为 dict")
        try:
            window = int(block.get("fixed_window_in_days") or 0)
        except (TypeError, ValueError):
            return None
        if window <= 0:
            return None
        mode = str(block.get("mode") or "open_day").strip().lower()
        if mode not in {"natural_day", "trading_day", "open_day"}:
            raise ValueError(f"goal.expiration.mode 无效: {mode!r}")
        return ExpirationConfig(window_days=window, mode=mode)

    @classmethod
    def _parse_stages(
        cls,
        block: Any,
        *,
        label: str,
        require_coverage: bool = False,
    ) -> Tuple[GoalStage, ...]:
        if block is None:
            return ()
        if not isinstance(block, dict):
            raise ValueError(f"{label} 须为 dict")
        stages_raw = block.get("stages")
        if not isinstance(stages_raw, list) or not stages_raw:
            raise ValueError(f"{label}.stages 须为非空 list")

        out_list: List[GoalStage] = []
        for idx, item in enumerate(stages_raw):
            out_list.append(
                cls._parse_stage_item(
                    item,
                    field_path=f"{label}.stages[{idx}]",
                    label=label,
                    index=idx,
                )
            )

        if require_coverage:
            cls._validate_stage_coverage(out_list, label=label)
        return tuple(out_list)

    @classmethod
    def _validate_stage_coverage(
        cls, stages: Sequence[GoalStage], *, label: str
    ) -> None:
        """保留给显式调用；默认不强制止盈/止损合计为 1。

        剩余仓位可由后续档位 / protect_loss / dynamic_loss / expiration / simulate_end 收口。
        """
        if any(stage.close_invest or stage.exit_ratio >= 1.0 - 1e-12 for stage in stages):
            return
        total = sum(float(stage.exit_ratio) for stage in stages)
        if total + 1e-12 < 1.0:
            raise ValueError(
                f"{label}.stages exit_ratio 合计={total:g} < 1（相对初始总仓位）"
            )

    @classmethod
    def _parse_stage_item(
        cls,
        item: Any,
        *,
        field_path: str,
        label: str,
        index: int,
    ) -> GoalStage:
        if not isinstance(item, dict):
            raise ValueError(f"{field_path} 须为 dict")

        custom_raw = item.get("custom")
        custom = str(custom_raw or "").strip() or None
        has_ratio = "ratio" in item and item.get("ratio") is not None and item.get("ratio") != ""

        if custom and has_ratio:
            raise ValueError(f"{field_path} 不可同时指定 ratio 与 custom")
        if not custom and not has_ratio:
            raise ValueError(f"{field_path} 须指定 ratio 或 custom")

        from core.infra.locale import (
            resolve_localized,
        )

        description = str(resolve_localized(item.get("description") or "")).strip()
        if custom and not description:
            raise ValueError(f"{field_path} 自定义目标须写 description")

        ratio: Optional[float] = float(item["ratio"]) if has_ratio else None

        # settings 不写 name；ratio 段按比例推断；custom 段默认用 custom 名。
        raw_name = str(item.get("name") or "").strip()
        if raw_name:
            name = raw_name
        elif custom:
            name = custom
        else:
            assert ratio is not None
            name = cls._to_stage_name(label=label, ratio=ratio)

        close_invest = item.get("close_invest") is True
        raw_exit = item.get("exit_ratio")
        if close_invest:
            exit_ratio = 1.0
        elif raw_exit is not None and raw_exit != "":
            exit_ratio = float(raw_exit)
            if exit_ratio < 0.0 or exit_ratio > 1.0:
                raise ValueError(f"{field_path}.exit_ratio 须在 [0, 1]")
        else:
            raise ValueError(
                f"{field_path} 须指定 close_invest=True 或 exit_ratio"
            )

        actions = cls._parse_actions(
            item.get("actions"), field_path=f"{field_path}.actions"
        )
        raw_id = str(item.get("id") or "").strip()
        kind = "stop_loss" if "stop_loss" in label else (
            "take_profit" if "take_profit" in label else "goal"
        )
        stage_id = raw_id or f"{kind}:{index}:{custom or name}"
        return GoalStage(
            ratio=ratio,
            name=name,
            close_invest=close_invest,
            exit_ratio=exit_ratio,
            actions=actions,
            custom=custom,
            description=description,
            stage_id=stage_id,
        )

    @classmethod
    def _parse_actions(cls, raw: Any, *, field_path: str) -> Tuple[str, ...]:
        if raw is None:
            return ()
        if not isinstance(raw, list):
            raise ValueError(f"{field_path} 须为 list")
        out: List[str] = []
        for idx, item in enumerate(raw):
            action = str(item or "").strip().lower()
            if not action:
                continue
            if action not in _ALLOWED_ACTIONS:
                raise ValueError(
                    f"{field_path}[{idx}] 非法: {item!r}；"
                    f"允许: {sorted(_ALLOWED_ACTIONS)}"
                )
            if action not in out:
                out.append(action)
        return tuple(out)

    @classmethod
    def _parse_side_loss(
        cls,
        block: Any,
        *,
        label: str,
        default_name: str,
    ) -> Optional[SideLossConfig]:
        if block is None:
            return None
        if not isinstance(block, dict):
            raise ValueError(f"{label} 须为 dict")
        if "ratio" not in block:
            raise ValueError(f"{label} 缺少 ratio")
        ratio = float(block["ratio"])
        close_invest = block.get("close_invest") is True
        raw_exit = block.get("exit_ratio")
        if close_invest:
            exit_ratio = 1.0
        elif raw_exit is not None and raw_exit != "":
            exit_ratio = float(raw_exit)
            if exit_ratio <= 0.0 or exit_ratio > 1.0:
                raise ValueError(f"{label}.exit_ratio 须在 (0, 1]")
        else:
            # 默认全平（与 settings_example 一致）
            close_invest = True
            exit_ratio = 1.0
        name = str(block.get("name") or "").strip() or default_name
        return SideLossConfig(
            ratio=ratio,
            close_invest=close_invest,
            exit_ratio=exit_ratio,
            name=name,
        )

    def custom_stage_keys(self) -> Tuple[str, ...]:
        """``stop_loss`` / ``take_profit`` 中出现过的 custom 名（去重、保序）。"""
        seen: List[str] = []
        for stages in (self.stop_loss_stages, self.take_profit_stages):
            for stage in stages:
                key = str(stage.custom or "").strip()
                if key and key not in seen:
                    seen.append(key)
        return tuple(seen)

    def exit_price(self, stage: GoalStage, basis_price: float) -> float:
        if stage.custom or stage.ratio is None:
            raise ValueError(
                f"custom stage {stage.stage_id!r} 无 ratio，不能计算 exit_price"
            )
        # ratio 基准随调用方；枚举止盈止损传入 hfq
        return HfqRoi.target_price(basis_price, stage.ratio)

    def to_dict(self) -> Dict[str, Any]:
        self.apply_defaults()
        return deepcopy(self.goal)


__all__ = [
    "ExpirationConfig",
    "GoalSettings",
    "GoalStage",
    "SideLossConfig",
]
