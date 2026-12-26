"""
升级「应用阶段」流水线。

**为何放在 ``userspace/system/updater``（发版源树见 ``core/infra/updater/core/orchestrator/``）：**

- **不能从 ``core/`` import 来跑流水线**：镜像时会覆盖 ``core/``。
- **不能放在 ``setup/``**：``setup/`` 在 ``managed_scope`` 内，覆盖时会换掉正在执行的脚本。
- **应放在 ``userspace/system/updater``**：不在发行 zip 的替换范围内；由 ``Updater.runtime.sync_orchestrator`` 写入。

版本探测（仅 GET 远端 ``system.json``）可由旧版 launcher/BFF 调用；**写盘升级**须在本模块所在路径执行（或单独子进程）。

约定摘要（详见 ``userspace/system/updater/README.md``）：
- 以新版 zip + ``managed_scope`` 对管辖路径做递归镜像；管辖外不动。
- **数据库迁移用的旧版期望 schema** 须在 ``_update_managed_scope`` **之前** 固化（见 ``_snapshot_core_table_schemas_before_managed_scope``）；收尾顺序：安装依赖 → 数据库迁移。
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import helper

# 供外部或测试引用时与 helper 一致（可选从 helper 再导出）
REMOTE_REPO = helper.REMOTE_REPO
VERSION_FILE = helper.VERSION_FILE
UPDATE_PLAN_FILE = helper.UPDATE_PLAN_FILE
REQUEST_TIMEOUT_SEC = helper.REQUEST_TIMEOUT_SEC
ZIP_DOWNLOAD_TIMEOUT_SEC = helper.ZIP_DOWNLOAD_TIMEOUT_SEC
PIPELINE_STEP_TOTAL = helper.PIPELINE_STEP_TOTAL

# CLI / 后续 UI 可调用的依赖安装接口（实现均在 ``helper``）
reinstall_runtime_dependencies_cli = helper.reinstall_runtime_dependencies_cli
python_for_repo_commands = helper.python_for_repo_commands
repo_venv_python = helper.repo_venv_python


@dataclass
class UpgradeContext:
    """单次升级所需上下文（字段随实现扩展）。"""

    repo_root: Path
    staging_dir: Optional[Path] = None
    zip_path: Optional[Path] = None
    update_plan: Optional[Dict[str, Any]] = None
    lift_out_backup_dir: Optional[Path] = None
    pre_mirror_schema_snapshot_path: Optional[Path] = None
    database_migration: Optional[helper.DatabaseMigrationResult] = None
    post_upgrade: Optional[helper.PostUpgradeResult] = None
    cleanup: Optional[helper.UpgradeCleanupResult] = None
    target_version: Optional[str] = None
    from_version: Optional[str] = None
    zip_url: Optional[str] = None
    probe_min_upgrade_from: Optional[str] = None
    probe_sha256: Optional[str] = None
    semantic_plans: Optional[Any] = None


def check_remote_has_newer_version(repo_root: Path) -> Optional[str]:
    """
    探测官网是否有比本地更新的版本（下载前校验 ``min_upgrade_from``）。

    主路径：官网 ``/api/v1/ntq-release/latest``（见 ``site_release``）。
    开发绕过：``NTQ_UPDATE_FORCE_NEWER_VERSION`` / ``NTQ_UPDATE_FORCE_RUN`` /
    ``NTQ_UPDATE_FORCE_PROBE_JSON``。

    可选：``NTQ_UPDATE_ALLOW_GIT_FALLBACK=1`` 时回退 Gitee/GitHub raw ``system.json``
    （无 min_upgrade_from 时不拒绝，仅比 version）。
    """
    import site_release

    local_ver = helper.read_local_version(repo_root)
    if local_ver is None:
        return None

    dev_newer = helper.dev_force_newer_version(local_ver)
    if dev_newer is not None:
        return dev_newer

    try:
        probe = site_release.fetch_release_probe(repo_root)
        site_release.assert_local_meets_min_upgrade_from(
            local_ver, probe.min_upgrade_from
        )
        if helper.semver_gt(probe.version, local_ver):
            return probe.version
        return None
    except site_release.MinUpgradeFromError:
        raise
    except site_release.ReleaseProbeError as exc:
        if not helper._env_truthy("NTQ_UPDATE_ALLOW_GIT_FALLBACK"):
            raise
        helper.pipeline_step_note(f"官网探测失败（{exc}），尝试 git raw 回退…")

    ref = helper.default_remote_ref()
    for base in helper.REMOTE_REPO:
        url = helper.raw_system_json_url(base, ref, helper.VERSION_FILE)
        if not url:
            continue
        remote = helper.http_get_json(url, helper.REQUEST_TIMEOUT_SEC)
        if remote is None:
            continue
        remote_ver = helper.extract_version_string(remote)
        if remote_ver is None:
            continue
        min_from = remote.get("min_upgrade_from")
        if isinstance(min_from, str) and min_from.strip():
            import site_release as sr

            sr.assert_local_meets_min_upgrade_from(local_ver, min_from.strip())
        if helper.semver_gt(remote_ver, local_ver):
            return remote_ver
        return None

    return None


def probe_release_for_upgrade(repo_root: Path) -> Optional[Any]:
    """
    返回官网 ``ReleaseProbe``（有更新时）；已最新返回 ``None``。
    供入口在跑流水线前写入 ctx（zip_url / min_upgrade_from）。
    """
    import site_release

    local_ver = helper.read_local_version(repo_root)
    if local_ver is None:
        return None

    dev_newer = helper.dev_force_newer_version(local_ver)
    if dev_newer is not None:
        # 开发绕过：无真实 zip_url，下载仍走 LOCAL_ZIP / git fallback
        return site_release.ReleaseProbe(
            version=dev_newer,
            min_upgrade_from=local_ver,
            zip_url="",
            sha256=None,
        )

    probe = site_release.fetch_release_probe(repo_root)
    site_release.assert_local_meets_min_upgrade_from(local_ver, probe.min_upgrade_from)
    if helper.semver_gt(probe.version, local_ver):
        return probe
    return None


def run_upgrade_pipeline(ctx: UpgradeContext) -> None:
    """
    应用升级编排。

    顺序：下载/解压/读 plan → **旧进程停服** → 备份并替换 userspace updater →
    re-exec → 镜像与迁移收尾。支持 marker 续跑（见 ``handoff``）。
    """
    import handoff

    marker = _prepare_marker(ctx)

    if not handoff.stage_reached(marker, "downloaded"):
        helper.pipeline_step_begin(1, "正在获取更新包")
        _download_latest_version_package(ctx)
        marker.zip_path = str(ctx.zip_path) if ctx.zip_path else None
        handoff.advance_stage(ctx.repo_root, marker, "downloaded")
        helper.pipeline_step_done(1, f"更新包已就绪（{ctx.zip_path}）")
    else:
        helper.pipeline_step_begin(1, "跳过下载（续跑）")
        if marker.zip_path:
            ctx.zip_path = Path(marker.zip_path)
        helper.pipeline_step_done(1, f"使用已有更新包（{ctx.zip_path}）")

    if not handoff.stage_reached(marker, "extracted"):
        helper.pipeline_step_begin(2, "正在解压更新包到临时目录")
        _extract_zip_to_staging(ctx)
        marker.staging_dir = str(ctx.staging_dir) if ctx.staging_dir else None
        handoff.advance_stage(ctx.repo_root, marker, "extracted")
        helper.pipeline_step_done(2, f"已解压到 {ctx.staging_dir}")
    else:
        helper.pipeline_step_begin(2, "跳过解压（续跑）")
        if marker.staging_dir:
            ctx.staging_dir = Path(marker.staging_dir)
        helper.pipeline_step_done(2, f"使用已有 staging（{ctx.staging_dir}）")

    if not handoff.stage_reached(marker, "plan_loaded"):
        helper.pipeline_step_begin(3, "正在读取升级计划（managed_scope）")
        _load_update_plan(ctx)
        _verify_package_min_upgrade_from(ctx)
        managed_count = len(ctx.update_plan.get("managed_scope", [])) if ctx.update_plan else 0
        handoff.advance_stage(ctx.repo_root, marker, "plan_loaded")
        helper.pipeline_step_done(3, f"共 {managed_count} 项待更新")
    else:
        helper.pipeline_step_begin(3, "跳过读取升级计划（续跑）")
        _load_update_plan(ctx)
        helper.pipeline_step_done(3, "已加载 update_plan")

    if not handoff.stage_reached(marker, "stopped"):
        helper.pipeline_step_begin(4, "正在停止运行中的应用（旧进程）")
        _kill_running_app(ctx)
        handoff.advance_stage(ctx.repo_root, marker, "stopped")
        helper.pipeline_step_done(4, "已尝试停止主进程（未配置停服钩子时跳过）")
    else:
        helper.pipeline_step_begin(4, "跳过停服（续跑）")
        helper.pipeline_step_done(4, "应用应已停止")

    if not handoff.stage_reached(marker, "updater_replaced"):
        helper.pipeline_step_begin(5, "正在 handoff：备份并切换 userspace updater")
        _handoff_replace_updater(ctx, marker)
        # re-exec 成功则不返回；失败已回滚并抛错
        helper.pipeline_step_done(5, "updater 已切换（若未见续跑则检查 re-exec）")
    else:
        helper.pipeline_step_begin(5, "跳过 updater handoff（续跑）")
        helper.pipeline_step_done(5, "已在新 updater 进程中")

    # —— 以下仅在 handoff 之后（或同进程测试跳过 re-exec）——
    if not handoff.stage_reached(marker, "lift_out"):
        helper.pipeline_step_begin(6, "正在备份需保留的用户数据（lift-out）")
        _backup_exceptions(ctx)
        handoff.advance_stage(ctx.repo_root, marker, "lift_out")
        if ctx.lift_out_backup_dir is not None:
            helper.pipeline_step_done(6, f"已备份至 {ctx.lift_out_backup_dir}")
        else:
            helper.pipeline_step_done(6, "无需备份的路径")
    else:
        helper.pipeline_step_begin(6, "跳过 lift-out（续跑）")
        helper.pipeline_step_done(6, "已完成")

    if not handoff.stage_reached(marker, "schema_snapshot"):
        helper.pipeline_step_begin(7, "正在快照数据库表结构（供迁移对照）")
        _snapshot_core_table_schemas_before_managed_scope(ctx)
        handoff.advance_stage(ctx.repo_root, marker, "schema_snapshot")
        if ctx.pre_mirror_schema_snapshot_path is not None:
            helper.pipeline_step_done(7, f"快照已保存（{ctx.pre_mirror_schema_snapshot_path}）")
        else:
            helper.pipeline_step_done(7, "已跳过 schema 快照")
    else:
        helper.pipeline_step_begin(7, "跳过 schema 快照（续跑）")
        helper.pipeline_step_done(7, "已完成")

    if not handoff.stage_reached(marker, "mirrored"):
        helper.pipeline_step_begin(8, "正在将新版本文件写入仓库（镜像 managed_scope）")
        _update_managed_scope(ctx)
        handoff.advance_stage(ctx.repo_root, marker, "mirrored")
        helper.pipeline_step_done(8, "核心文件已更新")
    else:
        helper.pipeline_step_begin(8, "跳过镜像（续跑）")
        helper.pipeline_step_done(8, "已完成")

    if not handoff.stage_reached(marker, "restored"):
        helper.pipeline_step_begin(9, "正在还原 lift-out 备份")
        _restore_exceptions(ctx)
        handoff.advance_stage(ctx.repo_root, marker, "restored")
        if ctx.lift_out_backup_dir is not None:
            helper.pipeline_step_done(9, "用户数据已还原")
        else:
            helper.pipeline_step_done(9, "无备份需还原")
    else:
        helper.pipeline_step_begin(9, "跳过还原（续跑）")
        helper.pipeline_step_done(9, "已完成")

    # 新 core 已就绪：可选拉起进度 UI（依赖 / DB / plan 等长步骤对用户可见）
    if not handoff.stage_reached(marker, "progress_ui"):
        helper.pipeline_step_begin(10, "准备升级进度界面（新 BFF/core）")
        _maybe_start_progress_ui(ctx)
        handoff.advance_stage(ctx.repo_root, marker, "progress_ui")
        helper.pipeline_step_done(10, "进度面可挂载（若已配置启动钩子）")
    else:
        helper.pipeline_step_begin(10, "跳过进度 UI 钩子（续跑）")
        helper.pipeline_step_done(10, "已完成")

    if not handoff.stage_reached(marker, "deps"):
        helper.pipeline_step_begin(11, "正在重装运行依赖（pip / UI）")
        if helper._env_truthy("NTQ_UPDATE_SKIP_RUNTIME_REINSTALL"):
            helper.pipeline_step_done(11, "已跳过（NTQ_UPDATE_SKIP_RUNTIME_REINSTALL）")
        else:
            _reinstall_dependencies(ctx)
            helper.pipeline_step_done(11, "运行依赖已重装")
        handoff.advance_stage(ctx.repo_root, marker, "deps")
    else:
        helper.pipeline_step_begin(11, "跳过依赖重装（续跑）")
        helper.pipeline_step_done(11, "已完成")

    if not handoff.stage_reached(marker, "migrated"):
        helper.pipeline_step_begin(12, "正在执行数据库迁移")
        _run_database_migrations(ctx)
        mig = ctx.database_migration
        if mig is not None and mig.skipped:
            helper.pipeline_step_done(12, mig.skipped_reason or "已跳过")
        elif mig is not None and mig.log_path is not None:
            helper.pipeline_step_done(12, f"迁移完成，日志 {mig.log_path}")
        else:
            helper.pipeline_step_done(12, "迁移完成")
        handoff.advance_stage(ctx.repo_root, marker, "migrated")
    else:
        helper.pipeline_step_begin(12, "跳过数据库迁移（续跑）")
        helper.pipeline_step_done(12, "已完成")

    if not handoff.stage_reached(marker, "semantic_plans"):
        helper.pipeline_step_begin(13, "正在执行语意 upgrade plan（Fast/Slow）")
        if helper._env_truthy("NTQ_UPDATE_SKIP_SEMANTIC_PLANS"):
            helper.pipeline_step_done(13, "已跳过（NTQ_UPDATE_SKIP_SEMANTIC_PLANS）")
        else:
            _run_semantic_plans(ctx, marker)
            sp = ctx.semantic_plans
            if sp is not None:
                helper.pipeline_step_done(
                    13,
                    f"plan {len(sp.plans_applied)} 个；fast {sp.fast_ops} / slow {sp.slow_ops}",
                )
            else:
                helper.pipeline_step_done(13, "无 plan 或已跳过")
        handoff.advance_stage(ctx.repo_root, marker, "semantic_plans")
    else:
        helper.pipeline_step_begin(13, "跳过语意 plan（续跑）")
        helper.pipeline_step_done(13, "已完成")

    if not handoff.stage_reached(marker, "post_upgrade"):
        helper.pipeline_step_begin(14, "正在执行升级后收尾动作")
        _trigger_core_extra_actions(ctx)
        _refresh_install_state(ctx)
        pu = ctx.post_upgrade
        if pu is not None and pu.skipped:
            helper.pipeline_step_done(14, pu.skipped_reason or "无注册动作，已跳过")
        elif pu is not None and pu.executed_count:
            helper.pipeline_step_done(14, f"已执行 {pu.executed_count} 项收尾动作")
        else:
            helper.pipeline_step_done(14, "收尾完成")
        handoff.advance_stage(ctx.repo_root, marker, "post_upgrade")
    else:
        helper.pipeline_step_begin(14, "跳过 post-upgrade（续跑）")
        helper.pipeline_step_done(14, "已完成")

    if not handoff.stage_reached(marker, "cleaned"):
        helper.pipeline_step_begin(15, "正在清理临时文件")
        _cleanup_staging(ctx)
        cleanup = ctx.cleanup
        if cleanup is not None and cleanup.skipped:
            helper.pipeline_step_done(15, cleanup.skipped_reason or "已跳过清理")
        elif cleanup is not None and cleanup.removed_paths:
            helper.pipeline_step_done(15, f"已清理 {len(cleanup.removed_paths)} 处临时文件")
        else:
            helper.pipeline_step_done(15, "无需清理的临时文件")
        handoff.advance_stage(ctx.repo_root, marker, "cleaned")
    else:
        helper.pipeline_step_begin(15, "跳过清理（续跑）")
        helper.pipeline_step_done(15, "已完成")

    handoff.advance_stage(ctx.repo_root, marker, "done")
    handoff.clear_marker(ctx.repo_root)


def _trigger_core_extra_actions(ctx: UpgradeContext) -> None:
    """
    主流程结束后，子进程执行 ``core/infra/updater/core/post_upgrade`` 已注册的收尾动作。

    用于 updater 在主镜像阶段无法安全完成的「反向」写盘（如同步 ``userspace/system/updater``）。
    注册表为空则跳过；结果写入 ``ctx.post_upgrade``。
    跳过整步：``NTQ_UPDATE_SKIP_POST_UPGRADE=1``。
    """
    ctx.post_upgrade = helper.spawn_post_upgrade_actions_cli(ctx.repo_root)


def _refresh_install_state(ctx: UpgradeContext) -> None:
    """升级成功后写回 install-state，避免下次启动走全量安装。"""
    helper.spawn_mark_install_state_cli(ctx.repo_root)


def _run_semantic_plans(ctx: UpgradeContext, marker) -> None:
    import upgrade_plan

    old_ver = (
        ctx.from_version
        or getattr(marker, "from_version", None)
        or helper.read_local_version(ctx.repo_root)
        or ""
    )
    new_ver = ctx.target_version or getattr(marker, "target_version", None) or ""
    if not old_ver or not new_ver:
        helper.pipeline_step_note("缺少 from/to 版本，跳过语意 plan")
        return
    ctx.semantic_plans = upgrade_plan.run_plans(
        ctx.repo_root, old_version=old_ver, new_version=new_ver
    )


def _prepare_marker(ctx: UpgradeContext):
    import handoff

    existing = handoff.load_marker(ctx.repo_root)
    if existing is not None and not handoff.stage_reached(existing, "done"):
        if existing.zip_path and ctx.zip_path is None:
            ctx.zip_path = Path(existing.zip_path)
        if existing.staging_dir and ctx.staging_dir is None:
            ctx.staging_dir = Path(existing.staging_dir)
        if existing.target_version and not ctx.target_version:
            ctx.target_version = existing.target_version
        if existing.from_version and not ctx.from_version:
            ctx.from_version = existing.from_version
        if existing.zip_url and not ctx.zip_url:
            ctx.zip_url = existing.zip_url
        return existing

    if not ctx.from_version:
        ctx.from_version = helper.read_local_version(ctx.repo_root)

    marker = handoff.UpgradeMarker(
        target_version=ctx.target_version or "",
        from_version=ctx.from_version or "",
        stage="probed",
        zip_url=ctx.zip_url,
        min_upgrade_from=ctx.probe_min_upgrade_from,
        sha256=ctx.probe_sha256,
    )
    handoff.save_marker(ctx.repo_root, marker)
    return marker


def _verify_package_min_upgrade_from(ctx: UpgradeContext) -> None:
    """包内 ``system.json.min_upgrade_from`` 二次校验（探测响应已在下载前检查）。"""
    import site_release

    if ctx.staging_dir is None:
        return
    local_ver = helper.read_local_version(ctx.repo_root)
    if not local_ver:
        return
    payload = helper.read_json_dict(ctx.staging_dir / helper.VERSION_FILE)
    if not payload:
        return
    min_from = payload.get("min_upgrade_from")
    if isinstance(min_from, str) and min_from.strip():
        site_release.assert_local_meets_min_upgrade_from(local_ver, min_from.strip())


def _handoff_replace_updater(ctx: UpgradeContext, marker) -> None:
    import handoff

    if ctx.staging_dir is None or not ctx.staging_dir.is_dir():
        raise RuntimeError("NTQ updater: staging_dir missing before handoff")

    backup = handoff.backup_userspace_updater(ctx.repo_root)
    marker.updater_backup_dir = str(backup)
    handoff.advance_stage(ctx.repo_root, marker, "updater_backed_up")
    helper.pipeline_step_note(f"旧 updater 已备份至 {backup}")

    try:
        written = handoff.replace_userspace_updater_from_staging(
            ctx.repo_root, ctx.staging_dir
        )
        helper.pipeline_step_note(f"已写入 {len(written)} 个 updater 文件")
        handoff.advance_stage(ctx.repo_root, marker, "updater_replaced")
    except Exception:
        helper.pipeline_step_note("覆盖 updater 失败，正在回滚备份…")
        handoff.restore_userspace_updater(ctx.repo_root, backup)
        raise

    if helper._env_truthy("NTQ_UPDATE_SKIP_REEXEC"):
        helper.pipeline_step_note("跳过 re-exec（NTQ_UPDATE_SKIP_REEXEC）；同进程继续")
        return

    try:
        handoff.reexec_userspace_updater(ctx.repo_root)
    except Exception:
        helper.pipeline_step_note("re-exec 失败，正在回滚 updater 备份…")
        handoff.restore_userspace_updater(ctx.repo_root, backup)
        # 回滚阶段，便于再次从 replace 前重试
        marker.stage = "stopped"
        handoff.save_marker(ctx.repo_root, marker)
        raise


def _download_latest_version_package(ctx: UpgradeContext) -> None:
    """
    主路径：官网探测给出的 ``zip_url``。
    开发：``NTQ_UPDATE_LOCAL_ZIP``。
    可选：``NTQ_UPDATE_ALLOW_GIT_FALLBACK=1`` 时回退分支 zip。
    """
    if ctx.zip_path is not None and ctx.zip_path.is_file():
        helper.pipeline_step_note(f"使用已有更新包：{ctx.zip_path}")
        return

    local_zip = helper.dev_local_zip_path()
    if local_zip is not None:
        helper.pipeline_step_note(f"使用本地 zip：{local_zip}")
        ctx.zip_path = local_zip
        return

    inbox = helper.update_bundle_dir(ctx.repo_root) / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)

    zip_url = (ctx.zip_url or "").strip()
    if not zip_url and ctx.target_version:
        # 续跑/缺 zip_url：再探一次官网
        try:
            import site_release

            probe = site_release.fetch_release_probe(ctx.repo_root)
            zip_url = probe.zip_url
            ctx.zip_url = zip_url
            ctx.probe_sha256 = probe.sha256
        except Exception as exc:
            helper.pipeline_step_note(f"补探官网 zip 失败：{exc}")

    if zip_url:
        dest = inbox / f"ntq-release-{ctx.target_version or 'latest'}.zip"
        helper.pipeline_step_note("正在从官网下载更新包…")
        ok, reason = helper.download_url_to_file_detail(
            zip_url, dest, helper.ZIP_DOWNLOAD_TIMEOUT_SEC
        )
        if ok:
            if ctx.probe_sha256:
                helper.verify_file_sha256(dest, ctx.probe_sha256)
            ctx.zip_path = dest
            return
        helper.pipeline_step_note(f"官网 zip 下载失败：{reason}")
        if not helper._env_truthy("NTQ_UPDATE_ALLOW_GIT_FALLBACK"):
            raise RuntimeError(f"NTQ updater: 官网 zip 下载失败: {reason}")

    if not helper._env_truthy("NTQ_UPDATE_ALLOW_GIT_FALLBACK"):
        raise RuntimeError(
            "NTQ updater: 无 zip_url 且未设置 NTQ_UPDATE_LOCAL_ZIP；"
            "请配置官网探测或本地 zip。"
        )

    ref = helper.default_remote_ref()
    dest = inbox / f"ntq-src-{ref}.zip"
    for base in helper.REMOTE_REPO:
        label = helper.remote_repo_label(base)
        helper.pipeline_step_note(f"git 回退：正在从 {label} 获取（分支 {ref}）…")
        ok, reason = helper.download_branch_archive_zip(
            base,
            ref,
            dest,
            timeout_sec=helper.ZIP_DOWNLOAD_TIMEOUT_SEC,
        )
        if ok:
            ctx.zip_path = dest
            return
        helper.pipeline_step_note(f"{label} 失败：{reason}；尝试下一镜像…")

    raise RuntimeError(
        "NTQ updater: 官网与 git 回退均无法获取更新包。"
        "可设置 NTQ_UPDATE_LOCAL_ZIP。"
    )


def _extract_zip_to_staging(ctx: UpgradeContext) -> None:
    """
    将 ``ctx.zip_path`` 解压到 ``userspace/system/.ntq/update/staging/current``，
    并把 ``ctx.staging_dir`` 设为 zip 内仓库根（单层 ``repo-ref/`` 时进入该子目录）。
    """
    z = ctx.zip_path
    if z is None or not z.is_file():
        raise RuntimeError("NTQ updater: zip_path is missing or not a file")

    root = helper.update_bundle_dir(ctx.repo_root)
    extract_parent = root / "staging" / "current"
    if extract_parent.exists():
        shutil.rmtree(extract_parent)
    extract_parent.mkdir(parents=True, exist_ok=True)

    try:
        helper.safe_extract_zip(z.resolve(), extract_parent)
        ctx.staging_dir = helper.resolve_archive_root(extract_parent)
    except Exception:
        if extract_parent.exists():
            shutil.rmtree(extract_parent, ignore_errors=True)
        raise


def _load_update_plan(ctx: UpgradeContext) -> None:
    """
    从 ``ctx.staging_dir`` 读取 ``update_plan.json``；若无则读 ``core/system.json`` 中的 ``update_plan``
    （与 ``SystemMeta`` 回退规则一致），校验后写入 ``ctx.update_plan``。
    """
    if ctx.staging_dir is None or not ctx.staging_dir.is_dir():
        raise RuntimeError("NTQ updater: staging_dir is missing before load_update_plan")
    ctx.update_plan = helper.load_update_plan_from_staging(ctx.staging_dir)
    _assert_staging_version_matches_target(ctx)


def _assert_staging_version_matches_target(ctx: UpgradeContext) -> None:
    """解压后校验包内 version == 探测目标，防止 CDN 串包。"""
    import os

    target = (ctx.target_version or "").strip()
    if not target or ctx.staging_dir is None:
        return
    # 开发绕过：FORCE_* 时 target 可能是 "dev"/伪造版本，与包内真实 version 不一致
    if helper._env_truthy("NTQ_UPDATE_FORCE_RUN") or (
        os.environ.get("NTQ_UPDATE_FORCE_NEWER_VERSION") or ""
    ).strip():
        helper.pipeline_step_note("跳过包版本一致性校验（NTQ_UPDATE_FORCE_*）")
        return
    payload = helper.read_json_dict(ctx.staging_dir / helper.VERSION_FILE)
    if not payload:
        raise RuntimeError(
            f"NTQ updater: staging 缺少 {helper.VERSION_FILE}，无法校验版本"
        )
    got = str(payload.get("version") or "").strip()
    if got != target:
        raise RuntimeError(
            f"NTQ updater: 更新包版本 {got or '?'} 与目标 {target} 不一致（疑似串包）"
        )


def _snapshot_core_table_schemas_before_managed_scope(ctx: UpgradeContext) -> None:
    """
    在 ``_update_managed_scope`` 覆盖或删除 ``core/`` 下文件 **之前**，把当前 ``core/tables`` 全量
    schema 写入 ``userspace/system/.ntq/update/cache/``；否则镜像后无法再读取升级前的代码期望。

    结果路径写入 ``ctx.pre_mirror_schema_snapshot_path``（跳过或未写入时为 ``None``）。
    """
    ctx.pre_mirror_schema_snapshot_path = helper.snapshot_core_table_schemas_for_migration(
        ctx.repo_root
    )


def _backup_exceptions(ctx: UpgradeContext) -> None:
    """
    **Lift-out**：对 ``update_ignored_paths`` 中落在 ``managed_scope`` 前缀下的已存在路径，
    在 ``_update_managed_scope`` 之前复制到 ``userspace/system/.ntq/update/lift-out/<UTC>/``，
    并写入 ``lift_out_manifest.json``；路径记在 ``ctx.lift_out_backup_dir``（无则 ``None``）。

    跳过位于 ``userspace/system/.ntq/update`` 下的路径，避免把缓存/ staging 拷进备份。
    """
    if ctx.update_plan is None:
        raise RuntimeError("NTQ updater: update_plan is missing before backup_exceptions")
    ctx.lift_out_backup_dir = helper.run_lift_out_backup(
        ctx.repo_root,
        ctx.update_plan["managed_scope"],
        ctx.update_plan["update_ignored_paths"],
    )


def _update_managed_scope(ctx: UpgradeContext) -> None:
    """
    **编排**：读旧/新 ``managed_scope`` → 删「已退出 map」的顶层项 → 对新表逐项删后从 staging 拷贝。

    单项语义为 **整棵目录或单个文件** 替换（无细粒度 merge）；全局保留名见 ``helper.is_global_preserve_managed_entry``。
    """
    _managed_scope_require_context(ctx)
    old_ms = _managed_scope_read_old(ctx)
    new_ms = _managed_scope_read_new(ctx)
    _managed_scope_remove_obsolete_top_levels(ctx, old_ms, new_ms)
    _managed_scope_install_each_from_staging(ctx, new_ms)


def _managed_scope_require_context(ctx: UpgradeContext) -> None:
    if ctx.staging_dir is None or not ctx.staging_dir.is_dir():
        raise RuntimeError("NTQ updater: staging_dir is missing before managed_scope update")
    if ctx.update_plan is None:
        raise RuntimeError("NTQ updater: update_plan is missing before managed_scope update")


def _managed_scope_read_old(ctx: UpgradeContext) -> List[str]:
    """升级前本地 ``core/system.json`` 中的 ``managed_scope``（可能为空）。"""
    return helper.read_managed_scope_from_repo(ctx.repo_root)


def _managed_scope_read_new(ctx: UpgradeContext) -> List[str]:
    """新版 ``update_plan`` 中的 ``managed_scope``（已由 ``_load_update_plan`` 校验）。"""
    return list(ctx.update_plan["managed_scope"])


def _managed_scope_remove_obsolete_top_levels(
    ctx: UpgradeContext, old_ms: List[str], new_ms: List[str]
) -> None:
    """旧 map 有、新 map 无的顶层路径整项删除（全局保留跳过）。"""
    helper.remove_obsolete_managed_top_levels(ctx.repo_root, old_ms, new_ms)


def _managed_scope_install_each_from_staging(ctx: UpgradeContext, new_ms: List[str]) -> None:
    """对新 map 每一项：删本地同名路径，再从 staging（含 ``payload_root``）覆盖拷贝。"""
    staging_dir = ctx.staging_dir
    plan = ctx.update_plan
    if staging_dir is None or plan is None:
        raise RuntimeError("NTQ updater: internal error, managed_scope context incomplete")
    helper.install_managed_items_from_staging(
        ctx.repo_root,
        staging_dir,
        plan["payload_root"],
        new_ms,
    )


def _restore_exceptions(ctx: UpgradeContext) -> None:
    """
    将 ``_backup_exceptions`` 产生的 lift-out 按 ``lift_out_manifest.json`` **覆盖还原**到 ``repo_root``。

    ``ctx.lift_out_backup_dir`` 为 ``None``（未备份）时直接返回。
    """
    if ctx.lift_out_backup_dir is None:
        return
    helper.run_lift_out_restore(ctx.repo_root, ctx.lift_out_backup_dir)


def _reinstall_dependencies(ctx: UpgradeContext) -> None:
    """
    **纯命令行** 重装运行期依赖（与后续 UI update 向导共用底层实现）。

    调用 ``reinstall_runtime_dependencies_cli``：可选根 ``requirements.txt``，再
    ``setup.core.orchestrator.install_ui_runtime(force=True)``（BFF + FED）。

    调试跳过：``NTQ_UPDATE_SKIP_RUNTIME_REINSTALL=1``；仅跳过根 requirements：
    ``NTQ_UPDATE_SKIP_ROOT_REQUIREMENTS=1``。
    """
    if helper._env_truthy("NTQ_UPDATE_SKIP_ROOT_REQUIREMENTS"):
        helper.pipeline_step_note("跳过根目录 requirements.txt（NTQ_UPDATE_SKIP_ROOT_REQUIREMENTS）")
    else:
        helper.pipeline_step_note("正在 pip install -r requirements.txt …")
    helper.pipeline_step_note("正在安装 UI 运行依赖（BFF / FED）…")
    helper.reinstall_runtime_dependencies_cli(ctx.repo_root, force=True)


def _run_database_migrations(ctx: UpgradeContext) -> None:
    """
    子进程调用 ``core.infra.db.core.migrate_manager apply``（见 ``helper.spawn_database_migration_cli``）。

    使用 ``ctx.pre_mirror_schema_snapshot_path``；无快照时默认 **失败**（见
    ``NTQ_UPDATE_ALLOW_MISSING_SCHEMA_SNAPSHOT``）。结果写入 ``ctx.database_migration``。
    跳过整步：``NTQ_UPDATE_SKIP_DB_MIGRATION=1``。
    """
    helper.pipeline_step_note("正在调用 core.infra.db.core.migrate_manager apply …")
    ctx.database_migration = helper.spawn_database_migration_cli(
        ctx.repo_root,
        ctx.pre_mirror_schema_snapshot_path,
    )


def _cleanup_staging(ctx: UpgradeContext) -> None:
    """
    清理本次升级在 ``userspace/system/.ntq/update`` 下产生的临时文件（staging、inbox zip、lift-out 等）。

    结果写入 ``ctx.cleanup``；并清空 ``ctx.staging_dir`` / ``ctx.zip_path``。
    跳过：``NTQ_UPDATE_SKIP_CLEANUP=1``；保留项见 ``helper.cleanup_after_upgrade`` 文档。
    """
    ctx.cleanup = helper.cleanup_after_upgrade(
        ctx.repo_root,
        staging_dir=ctx.staging_dir,
        zip_path=ctx.zip_path,
        lift_out_backup_dir=ctx.lift_out_backup_dir,
        pre_mirror_snapshot_path=ctx.pre_mirror_schema_snapshot_path,
    )
    ctx.staging_dir = None
    ctx.zip_path = None


def _kill_running_app(ctx: UpgradeContext) -> None:
    """
    通过环境变量钩子尝试停主进程（见 ``helper.kill_main_app_hooks``）。

    未配置任何钩子时 **no-op**：由 launcher 在调用流水线前停服，或配置 ``NTQ_UPDATE_KILL_CMD`` /
    ``NTQ_UPDATE_STOP_URL`` / ``NTQ_UPDATE_PID_FILE`` / ``NTQ_UPDATE_MAIN_PIDS``。
    """
    helper.kill_main_app_hooks(ctx.repo_root)


def _maybe_start_progress_ui(ctx: UpgradeContext) -> None:
    """
    新 core 镜像并还原后：可选拉起进度 BFF/FED（design §10.4）。

    钩子：``NTQ_UPDATE_START_PROGRESS_UI_CMD``（在 repo_root 下执行）。
    未配置则 no-op——launcher 亦可自行检测 marker.stage>=progress_ui 后打开 ``/update``。
    """
    helper.start_progress_ui_hooks(ctx.repo_root)
