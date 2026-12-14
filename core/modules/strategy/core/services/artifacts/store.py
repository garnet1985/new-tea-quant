"""统一仿真产物入口：定位 version / scan 日期目录、读写表、prune、进程内缓存。

``ArtifactStore`` 是基类（定位 / json / prune / 缓存）。
三步表形态不同，由子类覆盖：``EnumerateStore`` / ``PriceFactorStore`` / ``PortfolioStore``。
扫描走 ``scan_at`` → ``ScanStore``（``results/scan/{YYYYMMDD}/``，不复用仿真 version）。
"""
from __future__ import annotations

import json
import logging
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    ClassVar,
    Dict,
    List,
    Optional,
    Sequence,
    Tuple,
    Type,
    Union,
)

if TYPE_CHECKING:
    from core.modules.strategy.core.services.artifacts.scan_store import ScanStore

from core.infra.project_context import ProjectContext
from core.infra.utils import Utils
from core.modules.strategy.core.enums import SimulateKind
from core.modules.strategy.constants.artifacts import (
    ENTITIES_SUBDIR,
    ENTITY_IDS_FILE,
    ENTITY_LIST_FILE,
    EQUITY_CURVE_FILE,
    GOAL_ACHIEVEMENTS_SUFFIX,
    OVERALL_REPORT_FILE,
    PERFORMANCE_FILE,
    PRICE_INVESTMENTS_SUFFIX,
    RUNTIME_ENV_FILE,
    TRADES_FILE,
)
from core.modules.strategy.core.services.artifacts.io import ArtifactIO
from core.modules.strategy.core.services.artifacts.version_meta import VersionMetaStore
from core.modules.strategy.core.services.artifacts.tables.enum_investments import (
    GoalAchievementRow,
)
from core.modules.strategy.core.services.artifacts.tables.price_investments import (
    PriceInvestmentRow,
)

logger = logging.getLogger(__name__)

_KindLike = Union[SimulateKind, str]

_KIND_VALUES = {
    "enum": SimulateKind.ENUMERATE,
    "price": SimulateKind.PRICE_FACTOR,
    "portfolio": SimulateKind.PORTFOLIO,
}

_NAMED_FILES = {
    "runtime_env": RUNTIME_ENV_FILE,
    "entity_ids": ENTITY_IDS_FILE,
    "overall_report": OVERALL_REPORT_FILE,
    "entity_list": ENTITY_LIST_FILE,
    "performance": PERFORMANCE_FILE,
    "trades": TRADES_FILE,
    "equity_curve": EQUITY_CURVE_FILE,
}


def _read_next_version_id(meta: Dict[str, Any]) -> int:
    try:
        return max(int(meta.get("next_version_id") or 1), 1)
    except (TypeError, ValueError):
        return 1


def _resolve_positive_cap(
    max_versions: Optional[int],
    *,
    default: int,
    name: str = "max_versions",
) -> int:
    if max_versions is not None:
        try:
            value = int(max_versions)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"{name} 必须是正整数，收到: {max_versions!r}"
            ) from exc
        if value < 1:
            raise ValueError(f"{name} 必须 >= 1，收到: {value}")
        return value
    return int(default)


def _resolve_max_stale_envs(max_stale_envs: Optional[int] = None) -> int:
    return _resolve_positive_cap(
        max_stale_envs,
        default=ProjectContext.config.get_simulation_results_max_stale_envs(),
        name="max_stale_envs",
    )


def _resolve_scan_max_versions(max_versions: Optional[int] = None) -> int:
    return _resolve_positive_cap(
        max_versions,
        default=ProjectContext.config.get_scan_results_max_versions(),
        name="max_versions",
    )


def _iter_scan_date_dirs(scan_root: Path) -> List[Path]:
    root = Path(scan_root)
    if not root.is_dir():
        return []
    return [
        d
        for d in root.iterdir()
        if d.is_dir() and d.name.isdigit() and len(d.name) == 8
    ]


@dataclass
class _SettingsView:
    effective_settings: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ArtifactRuntime:
    """打开 version 后的 runtime 投影（供 P/O 组 job，不替代 RuntimeEnv 写模型）。"""

    strategy_key: str = ""
    strategy_path: str = ""
    market_id: str = ""
    settings_snapshot: _SettingsView = field(default_factory=_SettingsView)


class ArtifactStore:
    """一次仿真 version 的产物句柄。

    读一次缓存；reporter / analyzer 共用同一实例。
    直接构造基类无意义；``at`` / ``open`` 按 kind 返回子类。
    """

    KIND: ClassVar[Optional[SimulateKind]] = None
    SNAPSHOT_KEY: ClassVar[str] = "output_recorder"
    _CACHE: ClassVar[Dict[Tuple[str, str], "ArtifactStore"]] = {}

    def __init__(self, output_dir: Path, *, version_id: str) -> None:
        if type(self) is ArtifactStore:
            raise TypeError(
                "用 ArtifactStore.at(..., kind=) 或 EnumerateStore / "
                "PriceFactorStore / PortfolioStore"
            )
        self.output_dir = Path(output_dir)
        self.kind = self.KIND or SimulateKind.ENUMERATE
        self.version_id = str(version_id)
        self.runtime = ArtifactRuntime()
        self.start_date = ""
        self.end_date = ""
        self.entity_ids: List[str] = []
        self._runtime_loaded = False

    @classmethod
    def parse_kind(cls, kind: _KindLike) -> SimulateKind:
        if isinstance(kind, SimulateKind):
            if kind is SimulateKind.FULL:
                raise ValueError("ArtifactStore 不支持 kind=full")
            return kind
        mapped = _KIND_VALUES.get(str(kind or "").strip().lower())
        if mapped is None:
            raise ValueError(
                f"unsupported simulation kind: {kind!r} "
                f"(expected enum / price / portfolio)"
            )
        return mapped

    @classmethod
    def for_kind(cls, kind: _KindLike) -> Type["ArtifactStore"]:
        return _STORE_BY_KIND[cls.parse_kind(kind)]

    @classmethod
    def _require_kind(cls, kind: Optional[_KindLike] = None) -> SimulateKind:
        if cls.KIND is not None:
            if kind is not None:
                parsed = cls.parse_kind(kind)
                if parsed is not cls.KIND:
                    raise ValueError(
                        f"{cls.__name__} 的 kind 必须是 {cls.KIND.value}，收到: {kind!r}"
                    )
            return cls.KIND
        if kind is None or str(kind).strip() == "":
            raise ValueError("kind 不能为空")
        return cls.parse_kind(kind)

    @classmethod
    def simulations_root(
        cls,
        strategy_folder: Union[str, Path],
    ) -> Path:
        return ProjectContext.path.get_strategy_simulations_directory(
            Path(strategy_folder)
        )

    @classmethod
    def scan_root(
        cls,
        strategy_folder: Union[str, Path],
    ) -> Path:
        return ProjectContext.path.get_strategy_scan_results_directory(
            Path(strategy_folder)
        )

    @classmethod
    def step_dir_name(cls, kind: Optional[_KindLike] = None) -> str:
        parsed = cls._require_kind(kind)
        return parsed.value

    @classmethod
    def simulation_root(
        cls,
        strategy_folder: Union[str, Path],
        kind: Optional[_KindLike] = None,
    ) -> Path:
        """共享仿真根 ``results/simulations/``（三步共用 version id）。"""
        if cls.KIND is None:
            return cls.for_kind(cls._require_kind(kind)).simulations_root(
                strategy_folder
            )
        cls._require_kind(kind)
        return cls.simulations_root(strategy_folder)

    @classmethod
    def allocate(
        cls,
        strategy_folder: Union[str, Path],
        kind: Optional[_KindLike] = None,
        *,
        strategy_id: str = "",
        version_id: Optional[Union[str, int]] = None,
    ) -> "ArtifactStore":
        parsed = cls._require_kind(kind)
        impl = cls.for_kind(parsed)
        root = impl.simulations_root(strategy_folder)
        step_dir = impl.step_dir_name()
        reuse_vid = str(version_id or "").strip()
        if reuse_vid:
            output_dir = root / reuse_vid / step_dir
            output_dir.mkdir(parents=True, exist_ok=True)
            return impl.at(output_dir, version_id=reuse_vid)
        output_dir, new_vid = cls._allocate_version_dir(
            str(strategy_id or strategy_folder),
            root,
            step_dir,
        )
        return impl.at(output_dir, version_id=str(new_vid))

    @classmethod
    def resolve(
        cls,
        strategy_folder: Union[str, Path],
        kind: Optional[_KindLike] = None,
        version_id: str = "",
    ) -> "ArtifactStore":
        parsed = cls._require_kind(kind)
        vid = str(version_id or "").strip()
        if not vid:
            raise ValueError("version_id 不能为空")
        impl = cls.for_kind(parsed)
        root = impl.simulations_root(strategy_folder)
        output_dir = root / vid / impl.step_dir_name()
        if not output_dir.is_dir():
            raise FileNotFoundError(f"仿真 version 目录不存在: {output_dir}")
        return impl.open(output_dir, version_id=vid)

    @classmethod
    def latest(
        cls,
        strategy_folder: Union[str, Path],
        kind: Optional[_KindLike] = None,
    ) -> Optional["ArtifactStore"]:
        parsed = cls._require_kind(kind)
        impl = cls.for_kind(parsed)
        root = impl.simulations_root(strategy_folder)
        meta_path = root / "meta.json"
        if not meta_path.is_file():
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            latest_id = int(_read_next_version_id(meta)) - 1
        except Exception:
            return None
        if latest_id <= 0:
            return None
        output_dir = root / str(latest_id) / impl.step_dir_name()
        if not output_dir.is_dir():
            return None
        return impl.at(output_dir, version_id=str(latest_id))

    @classmethod
    def open(
        cls,
        output_dir: Union[str, Path],
        *,
        kind: Optional[_KindLike] = None,
        version_id: Optional[str] = None,
    ) -> "ArtifactStore":
        store = cls.at(output_dir, kind=kind, version_id=version_id)
        store._ensure_runtime()
        return store

    @classmethod
    def at(
        cls,
        output_dir: Union[str, Path],
        *,
        kind: Optional[_KindLike] = None,
        version_id: Optional[str] = None,
    ) -> "ArtifactStore":
        parsed = cls._require_kind(kind)
        impl = cls.for_kind(parsed)
        directory = Path(output_dir)
        vid = str(version_id or directory.name or "").strip() or "0"
        key = (
            parsed.value,
            str(directory.resolve()) if directory.exists() else str(directory),
        )
        cached = cls._CACHE.get(key)
        if cached is not None:
            if version_id is not None and str(version_id).strip():
                cached.version_id = str(version_id).strip()
            return cached
        store = impl(directory, version_id=vid)
        cls._CACHE[key] = store
        return store

    @classmethod
    def hydrate(
        cls,
        output_dir: Union[str, Path],
        *,
        kind: Optional[_KindLike] = None,
        version_id: str = "1",
        entity_ids: Optional[Sequence[str]] = None,
        start_date: str = "",
        end_date: str = "",
        strategy_key: str = "",
        strategy_path: str = "",
        market_id: str = "",
        effective_settings: Optional[Dict[str, Any]] = None,
    ) -> "ArtifactStore":
        """测试用：不读盘，填 identity。"""
        store = cls.at(output_dir, kind=kind, version_id=version_id)
        store.entity_ids = [str(x).strip() for x in (entity_ids or []) if str(x).strip()]
        store.start_date = str(start_date or "").strip()
        store.end_date = str(end_date or "").strip()
        key = str(strategy_key or "").strip()
        store.runtime = ArtifactRuntime(
            strategy_key=key,
            strategy_path=str(strategy_path or key).strip(),
            market_id=str(market_id or "").strip(),
            settings_snapshot=_SettingsView(
                effective_settings=dict(effective_settings or {}),
            ),
        )
        store._runtime_loaded = True
        return store

    @classmethod
    def clear_cache(cls) -> None:
        ArtifactStore._CACHE.clear()

    @classmethod
    def prune(
        cls,
        strategy_folder: Union[str, Path],
        *,
        env_fp: str,
        max_stale_envs: Optional[int] = None,
    ) -> Dict[str, Any]:
        """当前 ``env_fp`` 整组保留；过时环境超出上限则整组删除（含归因组）。"""
        folder = Path(strategy_folder)
        current = str(env_fp or "").strip()
        cap = _resolve_max_stale_envs(max_stale_envs)
        if not current:
            return {
                "ok": True,
                "strategy_folder": str(folder),
                "deleted_count": 0,
                "pruned_envs": [],
                "stale_envs": 0,
                "max_stale_envs": cap,
            }
        deleted, pruned_envs, stale_count = cls.prune_root(
            cls.simulations_root(folder),
            env_fp=current,
            max_stale_envs=cap,
            strategy_folder=folder,
        )
        return {
            "ok": True,
            "strategy_folder": str(folder),
            "deleted_count": deleted,
            "pruned_envs": pruned_envs,
            "stale_envs": stale_count,
            "max_stale_envs": cap,
        }

    @classmethod
    def prune_root(
        cls,
        simulation_root: Path,
        *,
        env_fp: str,
        max_stale_envs: Optional[int] = None,
        strategy_folder: Optional[Union[str, Path]] = None,
    ) -> Tuple[int, List[str], int]:
        root = Path(simulation_root)
        current = str(env_fp or "").strip()
        cap = _resolve_max_stale_envs(max_stale_envs)
        if not root.is_dir() or not current:
            return 0, [], 0
        groups = VersionMetaStore.group_version_ids_by_env_fp(root)
        stale = [
            (env, vids)
            for env, vids in groups.items()
            if env != current
        ]
        stale.sort(key=lambda item: int(item[1][0]) if item[1] else 0)
        excess = len(stale) - cap
        if excess <= 0:
            return 0, [], len(stale)
        deleted = 0
        pruned_envs: List[str] = []
        folder = Path(strategy_folder) if strategy_folder else None
        for env, vids in stale[:excess]:
            deleted += cls._delete_env_group(root, vids)
            if folder is not None:
                cls._delete_attribution_env(folder, env)
            pruned_envs.append(env)
        cls.clear_cache()
        return deleted, pruned_envs, len(stale)

    @classmethod
    def _delete_env_group(cls, simulations_root: Path, vids: Sequence[str]) -> int:
        deleted = 0
        root = Path(simulations_root)
        for vid in vids:
            for child_id in VersionMetaStore.bound_version_ids(root, str(vid)):
                VersionMetaStore.remove_version_from_registry(root, child_id)
                child_dir = root / child_id
                if child_dir.is_dir():
                    shutil.rmtree(child_dir, ignore_errors=True)
                    deleted += 1
            VersionMetaStore.remove_version_from_registry(root, vid)
            version_dir = root / str(vid)
            if not version_dir.is_dir():
                continue
            try:
                shutil.rmtree(version_dir)
                deleted += 1
                logger.info("Pruned simulation version dir: %s", version_dir)
            except Exception:
                logger.exception(
                    "Failed to prune simulation version dir: %s", version_dir
                )
        return deleted

    @classmethod
    def _delete_attribution_env(
        cls,
        strategy_folder: Union[str, Path],
        env_fp: str,
    ) -> None:
        fp = str(env_fp or "").strip()
        if not fp:
            return
        root = ProjectContext.path.get_strategy_attribution_directory(
            Path(strategy_folder)
        )
        if not root.is_dir():
            return
        meta_path = root / "meta.json"
        meta: Dict[str, Any] = {}
        if meta_path.is_file():
            try:
                raw = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception:
                raw = {}
            if isinstance(raw, dict):
                meta = raw
        registry = dict(meta.get("registry") or {}) if isinstance(meta.get("registry"), dict) else {}
        group_id = ""
        for gid, entry in registry.items():
            if isinstance(entry, dict) and str(entry.get("env_fp") or "").strip() == fp:
                group_id = str(gid).strip()
                break
        if not group_id:
            for child in root.iterdir():
                if not child.is_dir() or not child.name.isdigit():
                    continue
                payload = {}
                group_meta = child / "group_meta.json"
                if group_meta.is_file():
                    try:
                        loaded = json.loads(group_meta.read_text(encoding="utf-8"))
                    except Exception:
                        loaded = {}
                    if isinstance(loaded, dict):
                        payload = loaded
                if str(payload.get("env_fp") or "").strip() == fp:
                    group_id = child.name
                    break
        if not group_id:
            return
        group_dir = root / group_id
        if group_dir.is_dir():
            shutil.rmtree(group_dir)
        registry.pop(group_id, None)
        meta["registry"] = registry
        from core.infra.locale import resolve_localized

        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(
            json.dumps(resolve_localized(meta), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        logger.info("pruned attribution group=%s env=%s", group_id, fp[:8])

    @classmethod
    def prune_scan(
        cls,
        strategy_folder: Union[str, Path],
        *,
        max_versions: Optional[int] = None,
    ) -> Dict[str, Any]:
        folder = Path(strategy_folder)
        cap = _resolve_scan_max_versions(max_versions)
        deleted = cls.prune_scan_root(cls.scan_root(folder), max_versions=cap)
        return {
            "ok": True,
            "strategy_folder": str(folder),
            "deleted_count": deleted,
            "max_versions": cap,
        }

    @classmethod
    def prune_scan_root(
        cls,
        scan_root: Path,
        *,
        max_versions: Optional[int] = None,
    ) -> int:
        """keep-N：``results/scan/{YYYYMMDD}/``，保留最新日期目录。"""
        cap = _resolve_scan_max_versions(max_versions)
        date_dirs = _iter_scan_date_dirs(scan_root)
        if len(date_dirs) <= cap:
            return 0
        date_dirs.sort(key=lambda d: d.name, reverse=True)
        deleted = 0
        for old_dir in date_dirs[cap:]:
            try:
                shutil.rmtree(old_dir)
                deleted += 1
                logger.info("Pruned scan date dir: %s", old_dir)
            except Exception:
                logger.exception("Failed to prune scan date dir: %s", old_dir)
        return deleted

    @classmethod
    def _allocate_version_dir(
        cls,
        strategy_id: str,
        simulations_root: Path,
        step_dir: str,
    ) -> Tuple[Path, int]:
        simulations_root.mkdir(parents=True, exist_ok=True)
        meta_path = simulations_root / "meta.json"
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        else:
            meta = {}
        version_id = _read_next_version_id(meta)
        output_dir = simulations_root / str(version_id) / step_dir
        output_dir.mkdir(parents=True, exist_ok=True)
        meta["next_version_id"] = version_id + 1
        meta["last_updated"] = datetime.now().isoformat()
        meta["strategy_name"] = strategy_id
        meta.pop("pinned", None)
        meta_path.write_text(
            json.dumps(meta, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        VersionMetaStore.ensure_registry_entry(
            simulations_root,
            str(version_id),
        )
        logger.info(
            "Allocated simulation version: %s (id=%d, step=%s)",
            output_dir,
            version_id,
            step_dir,
        )
        return output_dir, version_id

    def to_snapshot(self) -> Dict[str, Any]:
        return {
            "output_dir": str(self.output_dir),
            "kind": self.kind.value,
            "version_id": self.version_id,
            "strategy_id": self.runtime.strategy_key,
            "version_dir_name": self.version_id,
        }

    @classmethod
    def from_snapshot(cls, snapshot: Dict[str, Any]) -> "ArtifactStore":
        kind = snapshot.get("kind") or SimulateKind.ENUMERATE
        return cls.at(
            Path(str(snapshot["output_dir"])),
            kind=kind,
            version_id=str(snapshot.get("version_id") or ""),
        )

    def entities_dir(self) -> Path:
        return self.output_dir / ENTITIES_SUBDIR

    def entity_file(self, entity_id: str, suffix: str) -> Path:
        eid = str(entity_id or "").strip().replace("/", "_")
        return self.entities_dir() / f"{eid}{suffix}"

    def ensure_entities_dir(self) -> Path:
        path = self.entities_dir()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @classmethod
    def named_path(cls, output_dir: Union[str, Path], name: str) -> Path:
        filename = _NAMED_FILES.get(str(name or "").strip())
        if not filename:
            raise ValueError(f"unknown artifact file: {name!r}")
        return Path(output_dir) / filename

    @classmethod
    def read_json_at(cls, output_dir: Union[str, Path], name: str) -> Dict[str, Any]:
        return ArtifactIO.read_json(cls.named_path(output_dir, name))

    @classmethod
    def write_json_at(
        cls,
        output_dir: Union[str, Path],
        name: str,
        payload: Any,
    ) -> Path:
        return ArtifactIO.write_json(cls.named_path(output_dir, name), payload)

    @classmethod
    def scan_at(
        cls,
        strategy_folder: Union[str, Path],
        scan_date: str,
    ) -> "ScanStore":
        from core.modules.strategy.core.services.artifacts.scan_store import ScanStore

        return ScanStore.at(strategy_folder, scan_date)

    def file(self, name: str) -> Path:
        filename = _NAMED_FILES.get(str(name or "").strip())
        if not filename:
            raise ValueError(f"unknown artifact file: {name!r}")
        return self.output_dir / filename

    def has_runtime_env(self) -> bool:
        return self.file("runtime_env").is_file()

    def has_investments(self, entity_id: str) -> bool:
        return False

    def read_json(self, name: str) -> Dict[str, Any]:
        path = (
            self.file(name)
            if name in _NAMED_FILES
            else self.output_dir / name
        )
        return ArtifactIO.read_json(path)

    def write_json(self, name: str, payload: Any) -> Path:
        path = (
            self.file(name)
            if name in _NAMED_FILES
            else self.output_dir / name
        )
        return ArtifactIO.write_json(path, payload)

    def read_text_lines(self, name: str) -> List[str]:
        path = (
            self.file(name)
            if name in _NAMED_FILES
            else self.output_dir / name
        )
        return ArtifactIO.read_text_lines(path)

    def write_text_lines(self, name: str, lines: Sequence[str]) -> Path:
        path = (
            self.file(name)
            if name in _NAMED_FILES
            else self.output_dir / name
        )
        return ArtifactIO.write_text_lines(path, lines)

    def _ensure_runtime(self) -> None:
        if self._runtime_loaded:
            return
        runtime_path = self.output_dir / RUNTIME_ENV_FILE
        if not runtime_path.is_file():
            raise FileNotFoundError(f"缺少 {RUNTIME_ENV_FILE}: {self.output_dir}")
        raw = ArtifactIO.read_json(runtime_path)
        archive = VersionMetaStore.read_archive_context(
            self.output_dir.parent.parent, self.version_id
        )
        entity_ids = ArtifactIO.read_text_lines(self.output_dir / ENTITY_IDS_FILE)
        if not entity_ids:
            entity_ids = list(archive.get("entity_ids") or [])
        period = {
            "start_date": str(archive.get("start_date") or "").strip(),
            "end_date": str(archive.get("end_date") or "").strip(),
        }
        if not period["start_date"] and not period["end_date"]:
            raw_period = raw.get("period") if isinstance(raw.get("period"), dict) else {}
            period = {
                "start_date": str(raw_period.get("start_date") or "").strip(),
                "end_date": str(raw_period.get("end_date") or "").strip(),
            }
        effective = dict(archive.get("effective_settings") or {})
        key = str(raw.get("strategy_key") or "").strip()
        self.runtime = ArtifactRuntime(
            strategy_key=key,
            strategy_path=str(raw.get("strategy_path") or key).strip(),
            market_id=str(raw.get("market_id") or "").strip(),
            settings_snapshot=_SettingsView(
                effective_settings=effective,
            ),
        )
        self.start_date = str(period.get("start_date") or "").strip()
        self.end_date = str(period.get("end_date") or "").strip()
        self.entity_ids = entity_ids
        self._runtime_loaded = True

    @staticmethod
    def _scan_suffix(directory: Path, suffix: str) -> List[str]:
        if not directory.is_dir():
            return []
        return sorted(
            entry.name[: -len(suffix)]
            for entry in directory.iterdir()
            if entry.is_file() and entry.name.endswith(suffix)
        )


class EnumerateStore(ArtifactStore):
    """enumerate version：``entities/{id}.json``（EnumResult）。"""

    KIND = SimulateKind.ENUMERATE

    @classmethod
    def simulation_root(
        cls,
        strategy_folder: Union[str, Path],
        kind: Optional[_KindLike] = None,
    ) -> Path:
        cls._require_kind(kind)
        return cls.simulations_root(strategy_folder)

    def list_investment_entities(self) -> List[str]:
        """磁盘上已有 ``entities/{id}.json`` 的 entity。"""
        return self._scan_suffix(self.entities_dir(), ".json")

    def has_investments(self, entity_id: str) -> bool:
        eid = str(entity_id or "").strip()
        if not eid:
            return False
        return (self.entities_dir() / f"{eid}.json").is_file()


class PriceFactorStore(ArtifactStore):
    """price_factor version：``entities/{id}_investments.csv`` + 分档卖出。"""

    KIND = SimulateKind.PRICE_FACTOR

    def __init__(self, output_dir: Path, *, version_id: str) -> None:
        super().__init__(output_dir, version_id=version_id)
        self._investments: Dict[str, List[PriceInvestmentRow]] = {}
        self._goals: Dict[str, List[GoalAchievementRow]] = {}

    def list_investment_entities(self) -> List[str]:
        """磁盘上已有 ``entities/{id}_investments.csv`` 的 entity。"""
        return self._scan_suffix(self.entities_dir(), PRICE_INVESTMENTS_SUFFIX)

    @classmethod
    def simulation_root(
        cls,
        strategy_folder: Union[str, Path],
        kind: Optional[_KindLike] = None,
    ) -> Path:
        cls._require_kind(kind)
        return cls.simulations_root(strategy_folder)

    def investments(self, entity_id: str) -> List[PriceInvestmentRow]:
        eid = str(entity_id or "").strip()
        cached = self._investments.get(eid)
        if cached is not None:
            return cached
        path = self.entity_file(eid, PRICE_INVESTMENTS_SUFFIX)
        if not path.is_file():
            self._investments[eid] = []
            return []
        out: List[PriceInvestmentRow] = []
        for raw in Utils.io.read_csv_to_dicts(path):
            row = PriceInvestmentRow.from_dict(raw)
            if not row.opportunity_id and not row.enter_date:
                continue
            out.append(row)
        self._investments[eid] = out
        return out

    def load_all_investments(
        self, entity_ids: Sequence[str]
    ) -> Dict[str, List[PriceInvestmentRow]]:
        return {
            str(eid): self.investments(eid)
            for eid in entity_ids
            if str(eid or "").strip()
        }

    def has_investments(self, entity_id: str) -> bool:
        path = self.entity_file(entity_id, PRICE_INVESTMENTS_SUFFIX)
        if not path.is_file():
            return False
        try:
            content = path.read_text(encoding="utf-8")
            lines = [line.strip() for line in content.split("\n") if line.strip()]
            return len(lines) >= 2
        except OSError:
            return False

    def write_investments(
        self,
        entity_id: str,
        rows: Sequence[Union[PriceInvestmentRow, Dict[str, Any]]],
    ) -> Path:
        path = self.entity_file(entity_id, PRICE_INVESTMENTS_SUFFIX)
        path.parent.mkdir(parents=True, exist_ok=True)
        payloads: List[Dict[str, Any]] = []
        for row in rows:
            if isinstance(row, PriceInvestmentRow):
                payloads.append(row.to_dict())
            else:
                payload = dict(row or {})
                payload.pop("completed_goals", None)
                payloads.append(payload)
        if not payloads:
            payloads = [{name: "" for name in PriceInvestmentRow.COLUMN_ORDER}]
        Utils.io.write_dicts_to_csv(
            path, payloads, preferred_order=list(PriceInvestmentRow.COLUMN_ORDER)
        )
        self._investments.pop(str(entity_id or "").strip(), None)
        return path

    def goals(self, entity_id: str) -> List[GoalAchievementRow]:
        eid = str(entity_id or "").strip()
        cached = self._goals.get(eid)
        if cached is not None:
            return cached
        path = self.entity_file(eid, GOAL_ACHIEVEMENTS_SUFFIX)
        out: List[GoalAchievementRow] = []
        for raw in Utils.io.read_csv_to_dicts(path):
            try:
                out.append(GoalAchievementRow.from_csv_row(raw))
            except ValueError:
                continue
        self._goals[eid] = out
        return out

    def write_goals(
        self,
        entity_id: str,
        rows: Sequence[Union[GoalAchievementRow, Dict[str, Any]]],
    ) -> Path:
        path = self.entity_file(entity_id, GOAL_ACHIEVEMENTS_SUFFIX)
        path.parent.mkdir(parents=True, exist_ok=True)
        payloads: List[Dict[str, Any]] = []
        for row in rows:
            if isinstance(row, GoalAchievementRow):
                payloads.append(row.to_csv_row())
            else:
                payloads.append(dict(row or {}))
        Utils.io.write_dicts_to_csv(
            path, payloads, preferred_order=list(GoalAchievementRow.COLUMN_ORDER)
        )
        self._goals.pop(str(entity_id or "").strip(), None)
        return path


class PortfolioStore(ArtifactStore):
    """portfolio version：trades / equity_curve json。"""

    KIND = SimulateKind.PORTFOLIO

    def has_investments(self, entity_id: str) -> bool:
        """成交记录里是否有这只股票。组合层没有逐股文件，只看 trades。"""
        eid = str(entity_id or "").strip()
        if not eid or not self.file("trades").is_file():
            return False
        try:
            raw = self.read_json("trades")
        except Exception:
            return False
        rows = raw if isinstance(raw, list) else []
        if isinstance(raw, dict):
            inner = raw.get("trades") or raw.get("items") or []
            rows = inner if isinstance(inner, list) else []
        for item in rows:
            if not isinstance(item, dict):
                continue
            if str(item.get("entity_id") or "").strip() == eid:
                return True
        return False

    @classmethod
    def simulation_root(
        cls,
        strategy_folder: Union[str, Path],
        kind: Optional[_KindLike] = None,
    ) -> Path:
        cls._require_kind(kind)
        return cls.simulations_root(strategy_folder)


_STORE_BY_KIND: Dict[SimulateKind, Type[ArtifactStore]] = {
    SimulateKind.ENUMERATE: EnumerateStore,
    SimulateKind.PRICE_FACTOR: PriceFactorStore,
    SimulateKind.PORTFOLIO: PortfolioStore,
}


__all__ = [
    "ArtifactRuntime",
    "ArtifactStore",
    "EnumerateStore",
    "PortfolioStore",
    "PriceFactorStore",
]
