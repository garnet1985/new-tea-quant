"""Tag 模块 Facade — discovery / ensure / calculate。

本文件:
- Tag: 对外 API（execute / refresh / list）
  边界: 编排入口；不负责 BE 细节（委托 Pipeline）
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from core.infra.project_context import ProjectContext
from core.modules.data_manager import DataManager
from core.modules.tag.core.data_class.scenario import Scenario
from core.modules.tag.core.engines.global_based import TagGlobalPipeline
from core.modules.tag.core.engines.non_time_series import TagNonTimeSeriesPipeline
from core.modules.tag.core.engines.per_entity.entity_based import TagEntityPipeline
from core.modules.tag.core.engines.shared.tag_settings import TagSettings
from core.modules.tag.core.engines.per_entity.slice_based import TagSlicePipeline
from core.modules.tag.const import TagExecutionMode
from core.modules.tag.core.services.discovery import DiscoveryService
from core.modules.tag.core.services.discovery.data.discovered_tag import (
    DiscoveredTagInfo,
)
from core.modules.tag.core.services.entity_list import TagEntityListResolver
from core.modules.tag.core.services.metadata_ensure import MetadataEnsureService

logger = logging.getLogger(__name__)


class Tag:
    """Tag 模块 Facade。"""

    def __init__(
        self,
        *,
        is_verbose: bool = False,
        dispatch_overrides: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.is_verbose = bool(is_verbose)
        self._dispatch_overrides = dict(dispatch_overrides or {})
        self.data_mgr = DataManager()
        self.tag_data_service = self.data_mgr.stock.tags
        self._by_id: Dict[str, DiscoveredTagInfo] = {}
        self._by_key: Dict[str, DiscoveredTagInfo] = {}
        self.refresh()

    def refresh(self) -> None:
        """重新 discovery（含未启用）。"""
        self._by_id = {}
        self._by_key = {}
        for info in DiscoveryService.discover_tags():
            self._by_id[info.id()] = info
            if info.key:
                # 后发现的同 key 已被 discovery 跳过；此处仅索引
                self._by_key.setdefault(info.key, info)
            if self.is_verbose:
                logger.info(
                    "发现 Tag: id=%s key=%s enabled=%s",
                    info.id(),
                    info.key,
                    info.is_enabled,
                )

    def list_ids(self, *, enabled_only: bool = True) -> List[str]:
        """已发现 tag 的路径 id（相对 tags 根）。"""
        items = list(self._by_id.values())
        if enabled_only:
            items = [t for t in items if t.is_enabled]
        return sorted(t.id() for t in items)

    def list_keys(self, *, enabled_only: bool = True) -> List[str]:
        items = list(self._by_id.values())
        if enabled_only:
            items = [t for t in items if t.is_enabled]
        return sorted({t.key or t.id() for t in items})

    def find(self, key_or_id: str) -> Optional[DiscoveredTagInfo]:
        needle = str(key_or_id or "").strip()
        if not needle:
            return None
        if needle in self._by_id:
            return self._by_id[needle]
        if needle in self._by_key:
            return self._by_key[needle]
        return DiscoveryService.find_tag(needle)

    @staticmethod
    def _require_enabled(info: DiscoveredTagInfo) -> Optional[DiscoveredTagInfo]:
        return info if info.is_enabled else None

    def execute(
        self,
        scenario_name: Optional[str] = None,
        settings: Optional[Dict[str, Any]] = None,
        *,
        tag_key: Optional[str] = None,
        on_pipeline_progress: Optional[Callable[[Dict[str, Any]], None]] = None,
        dry_run: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """执行 tag 计算。

        - ``settings`` + ``tag_key``：按内联 settings 跑（仍需 discovery 中的 hooks）
        - ``scenario_name``：按 meta.key 或路径
        - 都空：跑全部已启用
        """
        if settings is not None:
            key = str(tag_key or scenario_name or "").strip()
            if not key:
                print("execute(settings=...) 需要 tag_key 或 scenario_name", flush=True)
                return None
            return self._execute_inline_settings(
                settings,
                tag_key=key,
                on_progress=on_pipeline_progress,
                dry_run=dry_run,
            )

        if scenario_name:
            return self._execute_named(
                scenario_name,
                on_progress=on_pipeline_progress,
                dry_run=dry_run,
            )

        last: Optional[Dict[str, Any]] = None
        for info in DiscoveryService.get_enabled_tags(list(self._by_id.values())):
            last = self._execute_tag_info(
                info,
                on_progress=on_pipeline_progress,
                dry_run=dry_run,
            )
        return last

    def _execute_named(
        self,
        name_or_key: str,
        *,
        on_progress: Optional[Callable[[Dict[str, Any]], None]],
        dry_run: bool,
    ) -> Optional[Dict[str, Any]]:
        info = self.find(name_or_key)
        if info is None:
            print(f"找不到场景: {name_or_key}，跳过执行", flush=True)
            return None
        enabled = self._require_enabled(info)
        if enabled is None:
            print(f"场景 {info.id()} 未开启，跳过执行", flush=True)
            return None
        return self._execute_tag_info(
            enabled, on_progress=on_progress, dry_run=dry_run
        )

    def _execute_inline_settings(
        self,
        settings: Dict[str, Any],
        *,
        tag_key: str,
        on_progress: Optional[Callable[[Dict[str, Any]], None]],
        dry_run: bool,
    ) -> Optional[Dict[str, Any]]:
        info = self.find(tag_key)
        if info is None:
            print(
                f"inline settings 需要已 discovery 的 tag（含 tag.py）: {tag_key}",
                flush=True,
            )
            return None
        # 用调用方 settings 覆盖磁盘 settings，但保留 hooks 定位信息
        merged_info = DiscoveredTagInfo(
            unique_relative_path=info.unique_relative_path,
            tag_file=info.tag_file,
            settings_file=info.settings_file,
            folder=info.folder,
            key=info.key,
            display_name=info.display_name,
            is_enabled=bool(settings.get("is_enabled", info.is_enabled)),
            settings=dict(settings),
            hooks_class=info.hooks_class,
            hooks_module_path=info.hooks_module_path,
            hooks_class_name=info.hooks_class_name,
            hooks_file_path=info.hooks_file_path,
        )
        enabled = self._require_enabled(merged_info)
        if enabled is None:
            print(f"场景 {info.id()} 未开启，跳过执行", flush=True)
            return None
        return self._execute_tag_info(
            enabled, on_progress=on_progress, dry_run=dry_run
        )

    def _execute_tag_info(
        self,
        tag_info: DiscoveredTagInfo,
        *,
        on_progress: Optional[Callable[[Dict[str, Any]], None]],
        dry_run: bool,
    ) -> Optional[Dict[str, Any]]:
        tag_key = tag_info.id()
        ts = TagSettings.from_dict(dict(tag_info.settings or {}), tag_key=tag_key)
        report = ts.validate()
        if not report.is_usable():
            print(f"Tag settings 校验失败: {tag_key} errors={report.errors}", flush=True)
            logger.info("Tag settings 校验失败: %s errors=%s", tag_key, report.errors)
            return None
        if not ts.is_enabled:
            print(f"场景 {tag_key} 未开启，跳过执行", flush=True)
            return None

        scenario = Scenario.from_tag_settings(ts)
        effective_dry_run = bool(dry_run or ts.is_dry_run)
        scenario.is_dry_run = effective_dry_run
        if not self.tag_data_service:
            print("无法获取 tag_data_service，跳过执行", flush=True)
            return None
        MetadataEnsureService(self.tag_data_service).ensure(scenario)

        entity_limit = self._dispatch_overrides.get("entity_limit")
        route = ts.data.base_route()
        entity_ids = TagEntityListResolver.resolve(
            scenario,
            entity_limit=int(entity_limit) if entity_limit is not None else None,
            tag_info=tag_info,
            settings=ts,
            apply_hook=(route == "per_entity"),
        )
        if not entity_ids:
            print(f"无法获取实体列表，跳过执行: {tag_key}", flush=True)
            return None

        run_kwargs = dict(
            tag_info=tag_info,
            scenario=scenario,
            entity_ids=entity_ids,
            tag_data_service=self.tag_data_service,
            dry_run=effective_dry_run,
            on_progress=on_progress,
        )

        if route == "global":
            result = TagGlobalPipeline.run(**run_kwargs)
            self._save_performance_report(
                result,
                scenario,
                tag_key,
                "global",
                entity_count=len(entity_ids),
            )
            return result

        if route == "non_time_series":
            result = TagNonTimeSeriesPipeline.run(**run_kwargs)
            self._save_performance_report(
                result,
                scenario,
                tag_key,
                "non_time_series",
                entity_count=len(entity_ids),
            )
            return result

        mode = scenario.execution_mode
        if mode == TagExecutionMode.SLICE_BASED.value:
            result = TagSlicePipeline.run(**run_kwargs)
            self._save_performance_report(
                result,
                scenario,
                tag_key,
                "slice_based",
                entity_count=len(entity_ids),
            )
            return result

        result = TagEntityPipeline.run(**run_kwargs)
        self._save_performance_report(
            result,
            scenario,
            tag_key,
            "entity_based",
            entity_count=len(entity_ids),
        )
        return result

    def _save_performance_report(
        self,
        result: Optional[Dict[str, Any]],
        scenario: Scenario,
        tag_key: str,
        execution_mode: str,
        *,
        entity_count: int = 0,
    ) -> None:
        if not result:
            return
        try:
            report = {
                "schema_version": 1,
                "report_kind": "tag_performance",
                "timestamp": datetime.now().isoformat(),
                "scenario_name": scenario.name,
                "tag_key": tag_key,
                "execution_mode": execution_mode,
                "summary": {
                    "wall_clock_seconds": round(
                        float(result.get("elapsed_seconds") or 0), 3
                    ),
                    "total_jobs": result.get("jobs", 0),
                    "ok_jobs": result.get("ok", 0),
                    "failed_jobs": result.get("fail", 0),
                    "tag_values_count": result.get("tag_values_count", 0),
                    "saved_tag_values": result.get("saved_tag_values", 0),
                    "dry_run": bool(result.get("dry_run")),
                    "entity_count": int(entity_count or 0),
                },
            }
            tags_root = ProjectContext.path.get_tags_root()
            results_dir = Path(tags_root) / tag_key / "results" / "performance"
            results_dir.mkdir(parents=True, exist_ok=True)
            version = 1
            while (results_dir / str(version)).exists():
                version += 1
            version_dir = results_dir / str(version)
            version_dir.mkdir(parents=True, exist_ok=True)
            report_path = version_dir / "0_performance_report.json"
            with open(report_path, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            logger.info(
                "[%s] 性能报告已保存: %s (version=%d)",
                tag_key,
                report_path,
                version,
            )
        except Exception as exc:
            logger.warning("[%s] 保存性能报告失败: %s", tag_key, exc)

        self._trace_feature_run(
            result,
            tag_key=tag_key,
            execution_mode=execution_mode,
            entity_count=entity_count,
        )

    @staticmethod
    def _trace_feature_run(
        result: Optional[Dict[str, Any]],
        *,
        tag_key: str,
        execution_mode: str,
        entity_count: int = 0,
    ) -> None:
        """After performance report is written — emit usage event (best-effort)."""
        if not result:
            return
        try:
            from core.infra.trace import Trace

            mode = str(execution_mode or "").strip().lower() or "unknown"
            entities = int(entity_count or 0)
            if entities <= 0:
                raw_ids = result.get("entity_ids")
                if isinstance(raw_ids, list):
                    entities = len(raw_ids)
            Trace.track(
                "feature.run",
                {
                    "action": f"tag.{mode}",
                    "key": str(tag_key or "")[:64] or "unknown",
                    "mode": mode,
                    "success": bool(result.get("success")),
                    "elapsed_seconds": float(result.get("elapsed_seconds") or 0.0),
                    "entity_count": entities,
                    "job_count": int(result.get("ok") or result.get("jobs") or 0),
                },
            )
        except Exception:
            return

    @staticmethod
    def is_valid_path(relative_path: str) -> bool:
        """脚手架路径段是否机器可读（ASCII 标识符段）。"""
        from .services.discovery.path_rules import TagPathRules

        return TagPathRules.is_machine_readable_path(relative_path)

    # --- 跨模块 discovery / 进度 IO（异步壳在 BFF / agent，勿 deep-import services）---

    @staticmethod
    def list_tag_infos(*, enabled_only: bool = False) -> List[Dict[str, Any]]:
        """返回标签元数据列表（一次 discovery，不构造 DataManager）。"""
        tags = DiscoveryService.discover_tags()
        if enabled_only:
            tags = [t for t in tags if t.is_enabled]
        return [Tag._to_info_dict(info) for info in tags]

    @staticmethod
    def get_tag_info(
        key_or_id: str,
        *,
        enabled_only: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """按 ``meta.key`` 或相对路径查找元数据；未命中返回 ``None``。"""
        needle = str(key_or_id or "").strip()
        if not needle:
            return None
        for tag in DiscoveryService.discover_tags():
            if enabled_only and not tag.is_enabled:
                continue
            if needle in (str(tag.key or "").strip(), str(tag.id() or "").strip()):
                return Tag._to_info_dict(tag)
        return None

    @staticmethod
    def resolve_path(key_or_id: str) -> str:
        """``meta.key`` 或 path → userspace 相对 path。不存在则 ``FileNotFoundError``。"""
        info = DiscoveryService.find_tag(key_or_id)
        if info is None:
            raise FileNotFoundError(f"找不到标签: {key_or_id}")
        return str(info.id())

    @staticmethod
    def resolve_folder(key_or_id: str) -> Path:
        """``meta.key`` / path → 绝对标签目录。"""
        info = DiscoveryService.find_tag(key_or_id)
        if info is not None:
            return Path(info.folder)
        needle = str(key_or_id or "").strip().strip("/")
        if not needle or not Tag.is_valid_path(needle):
            raise FileNotFoundError(f"找不到标签: {key_or_id}")
        folder = ProjectContext.path.get_tags_root() / needle
        if not folder.is_dir():
            raise FileNotFoundError(f"找不到标签: {key_or_id}")
        return folder.resolve()

    @staticmethod
    def load_hooks_class(tag_folder: Path, tag_key: str):
        """加载 ``tag.py`` 中的 ``TagHooks`` 子类；失败返回 ``None``。"""
        from .services.discovery.hooks_loader import TagHooksLoader

        return TagHooksLoader.load_hooks_class(Path(tag_folder), str(tag_key))

    @staticmethod
    def get_run_progress(*, tag_key: str, job_id: str) -> Optional[Dict[str, Any]]:
        """读取一次异步打标进度（供轮询）。"""
        from .services.progress import TagRunProgress

        return TagRunProgress.get_poll_dto(tag_key=tag_key, job_id=job_id)

    @staticmethod
    def seed_run_progress(tag_key: str, job_id: str) -> None:
        from .services.progress import TagRunProgress

        TagRunProgress.for_job(tag_key, job_id).seed()

    @staticmethod
    def mark_run_running(tag_key: str, job_id: str, *, label: str | None = None) -> None:
        from .services.progress import TagRunProgress

        TagRunProgress.for_job(tag_key, job_id).mark_running(label=label)

    @staticmethod
    def complete_run_progress(tag_key: str, job_id: str) -> None:
        from .services.progress import TagRunProgress

        TagRunProgress.for_job(tag_key, job_id).complete()

    @staticmethod
    def fail_run_progress(tag_key: str, job_id: str, message: str) -> None:
        from .services.progress import TagRunProgress

        TagRunProgress.for_job(tag_key, job_id).fail(str(message))

    @staticmethod
    def run_progress_callback(tag_key: str, job_id: str):
        """返回可传给 ``execute(on_pipeline_progress=...)`` 的进度回调。"""
        from .services.progress import TagRunProgress

        return TagRunProgress.for_job(tag_key, job_id).on_progress_callback()

    # --- userspace 制品用例（CLI / agent 薄封装；实现在 artifact_ops）---

    @staticmethod
    def scaffold_from_template(raw_path: str) -> Dict[str, Any]:
        """从 ``_template/empty_scenario`` 新建标签目录；meta.key 写叶名。"""
        from .services.artifact_ops import TagArtifactOps

        return TagArtifactOps.scaffold_from_template(raw_path)

    @staticmethod
    def apply_settings_patch(
        *,
        key: str,
        tag_py: str = "",
        settings_py: str = "",
    ) -> Dict[str, Any]:
        """覆盖标签制品文件（合并 settings 默认块）。"""
        from .services.artifact_ops import TagArtifactOps

        return TagArtifactOps.apply_settings_patch(
            key=key, tag_py=tag_py, settings_py=settings_py
        )

    @staticmethod
    def set_enabled(key_or_id: str, enabled: bool) -> Dict[str, Any]:
        """改写 ``settings.py`` 的 ``is_enabled``（经 ModuleManager typed 写路径）。"""
        name = str(key_or_id or "").strip()
        if not name:
            raise ValueError("tag key 不能为空")
        from core.infra.module_manager import ModuleManager
        from core.modules.tag.manager_bridge import KIND, wire_module_manager

        wire_module_manager()
        info = Tag.get_tag_info(name, enabled_only=False)
        key = str((info or {}).get("key") or name).strip()
        ModuleManager.set_enabled(ModuleManager.typed_name(KIND, key), bool(enabled))
        updated = Tag.get_tag_info(key, enabled_only=False)
        if updated is None:
            raise ValueError(f"写入后无法加载标签: {key}")
        return updated

    @staticmethod
    def validate_artifact(*, key: str) -> Dict[str, Any]:
        """校验标签 settings / hooks；不启动打标。"""
        from .services.artifact_ops import TagArtifactOps

        return TagArtifactOps.validate_artifact(key=key)

    @staticmethod
    def interpret_execute_result(result: Any) -> None:
        """校验 ``execute`` 返回值；失败抛 ``RuntimeError``。"""
        from .services.artifact_ops import TagArtifactOps

        TagArtifactOps.interpret_execute_result(result)

    @staticmethod
    def list_definitions(
        tag_ref: str,
    ) -> tuple[List[Dict[str, Any]], Optional[str]]:
        """某 tag 的 ``tag_definitions`` 行；``(rows, error)``。未找到时 rows=[]。"""
        needle = str(tag_ref or "").strip()
        if not needle:
            return [], "tag 不能为空"
        info = Tag.get_tag_info(needle)
        if info is None:
            return [], f"未找到 tag: {needle}（可用 meta.key，如 market_cap_tier）"
        settings = info.get("settings") if isinstance(info, dict) else None
        raw = settings.get("tag_definitions") if isinstance(settings, dict) else None
        if not isinstance(raw, list):
            return [], None
        rows: List[Dict[str, Any]] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            rows.append(
                {
                    "value": name,
                    "name": name,
                    "display_name": str(item.get("display_name") or "").strip(),
                    "description": str(item.get("description") or "").strip(),
                }
            )
        return rows, None

    @staticmethod
    def fetch_catalog_page(
        page: int,
        limit: int,
    ):
        """UI 标签列表页：``(items, total, data_end)``。"""
        from .services.catalog import TagUiCatalog

        return TagUiCatalog.fetch_page(page, limit)

    @staticmethod
    def fetch_visualization(
        tag_key: str, entity_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """标签可视化读模型；未知标签返回 ``None``。"""
        from .services.visualization import TagVisualization

        return TagVisualization.fetch(tag_key, entity_id)

    @staticmethod
    def _to_info_dict(info: DiscoveredTagInfo) -> Dict[str, Any]:
        path_id = str(info.id() or "")
        return {
            "unique_relative_path": path_id,
            "relative_path": path_id,
            "key": str(info.key or ""),
            "display_name": str(info.display_name or ""),
            "is_enabled": bool(info.is_enabled),
            "folder": str(Path(info.folder)),
            "tag_file": str(Path(info.tag_file)),
            "settings_file": str(Path(info.settings_file)),
            "hooks_class_name": str(info.hooks_class_name or ""),
            "settings": dict(info.settings or {}),
        }


__all__ = ["Tag"]
