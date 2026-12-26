"""语意化 upgrade plan：加载、过滤、Fast 排队、Slow 合并、幂等日志。

Plan 文件（YAML/JSON）放在镜像后的::

    <repo>/core/infra/updater/upgrade_plans/*.yaml

每份至少含 ``id``、``to_version``；可选 ``from_version``、``fast``、``slow``。
"""
from __future__ import annotations

import ast
import importlib
import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import helper

PLANS_REL = Path("core") / "infra" / "updater" / "upgrade_plans"
LOG_FILE = "upgrade_plan_log.json"

KNOWN_FAST_OPS = frozenset(
    {
        "settings_key_rename",
        "settings_key_move",
        "settings_key_delete",
        "run_python",
    }
)
KNOWN_SLOW_OPS = frozenset(
    {
        "renew_data_key",
        "renew_table",
    }
)


class UpgradePlanError(RuntimeError):
    """语意 plan 解析或执行失败。"""


@dataclass
class PlanOp:
    op: str
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def non_coalesce(self) -> bool:
        return bool(self.raw.get("non_coalesce"))

    def coalesce_key(self) -> str:
        if self.op == "renew_data_key":
            return str(self.raw.get("coalesce_key") or self.raw.get("data_key") or "").strip()
        if self.op == "renew_table":
            return str(
                self.raw.get("coalesce_key")
                or self.raw.get("update_key")
                or self.raw.get("table")
                or ""
            ).strip()
        return str(self.raw.get("coalesce_key") or self.op).strip()


@dataclass
class UpgradePlanDoc:
    id: str
    to_version: str
    from_version: Optional[str] = None
    fast: List[PlanOp] = field(default_factory=list)
    slow: List[PlanOp] = field(default_factory=list)
    source_path: Optional[str] = None


@dataclass
class PlanRunResult:
    plans_applied: List[str] = field(default_factory=list)
    fast_ops: int = 0
    slow_ops: int = 0
    skipped_plan_ids: List[str] = field(default_factory=list)


def plans_dir(repo_root: Path) -> Path:
    return (repo_root / PLANS_REL).resolve()


def log_path(repo_root: Path) -> Path:
    return helper.update_bundle_dir(repo_root) / "cache" / LOG_FILE


def load_applied_log(repo_root: Path) -> Dict[str, Any]:
    raw = helper.read_json_dict(log_path(repo_root))
    if not isinstance(raw, dict):
        return {"plan_ids": [], "op_ids": []}
    return {
        "plan_ids": list(raw.get("plan_ids") or []),
        "op_ids": list(raw.get("op_ids") or []),
    }


def save_applied_log(repo_root: Path, log: Dict[str, Any]) -> None:
    path = log_path(repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def load_all_plans(repo_root: Path) -> List[UpgradePlanDoc]:
    root = plans_dir(repo_root)
    if not root.is_dir():
        return []
    out: List[UpgradePlanDoc] = []
    for path in sorted(root.iterdir()):
        if path.suffix.lower() not in (".yaml", ".yml", ".json"):
            continue
        if path.name.startswith("_"):
            continue
        out.append(parse_plan_file(path))
    return out


def parse_plan_file(path: Path) -> UpgradePlanDoc:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
    else:
        import yaml

        data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise UpgradePlanError(f"plan 不是对象: {path}")
    return parse_plan_dict(data, source_path=str(path))


def parse_plan_dict(data: Dict[str, Any], *, source_path: Optional[str] = None) -> UpgradePlanDoc:
    pid = str(data.get("id") or "").strip()
    to_ver = str(data.get("to_version") or "").strip()
    if not pid or not to_ver:
        raise UpgradePlanError(f"plan 缺少 id/to_version: {source_path or data!r}")
    from_raw = data.get("from_version")
    from_ver = str(from_raw).strip() if isinstance(from_raw, str) and from_raw.strip() else None

    fast: List[PlanOp] = []
    for i, item in enumerate(data.get("fast") or []):
        if not isinstance(item, dict):
            raise UpgradePlanError(f"{pid} fast[{i}] 不是对象")
        op = str(item.get("op") or "").strip()
        if op not in KNOWN_FAST_OPS:
            raise UpgradePlanError(f"{pid} 未知 fast op: {op!r}")
        fast.append(PlanOp(op=op, raw=dict(item)))

    slow: List[PlanOp] = []
    for i, item in enumerate(data.get("slow") or []):
        if not isinstance(item, dict):
            raise UpgradePlanError(f"{pid} slow[{i}] 不是对象")
        op = str(item.get("op") or "").strip()
        if op not in KNOWN_SLOW_OPS:
            raise UpgradePlanError(f"{pid} 未知 slow op: {op!r}")
        slow.append(PlanOp(op=op, raw=dict(item)))

    return UpgradePlanDoc(
        id=pid,
        to_version=to_ver,
        from_version=from_ver,
        fast=fast,
        slow=slow,
        source_path=source_path,
    )


def filter_plans_for_upgrade(
    plans: Sequence[UpgradePlanDoc],
    *,
    old_version: str,
    new_version: str,
) -> List[UpgradePlanDoc]:
    """
    选取 ``to_version`` 落在 ``(old_version, new_version]`` 的 plan。
    若 plan 带 ``from_version``，还要求 ``old_version >= from_version``。
    """
    selected: List[UpgradePlanDoc] = []
    for p in plans:
        if not helper.semver_gt(p.to_version, old_version):
            continue
        if helper.semver_gt(p.to_version, new_version):
            continue
        if p.from_version and not helper.semver_ge(old_version, p.from_version):
            helper.pipeline_step_note(
                f"跳过 plan {p.id}：本地 {old_version} < from_version {p.from_version}"
            )
            continue
        selected.append(p)
    selected.sort(key=lambda x: helper.semver_tuple(x.to_version) or (0,))
    return selected


def coalesce_slow_ops(ops: Sequence[PlanOp]) -> List[PlanOp]:
    """
    可合并的 slow（默认）按 coalesce_key 去重，保留最后一次声明。
    ``non_coalesce: true`` 的保持原序、不去重合并进桶。
    """
    out: List[PlanOp] = []
    buckets: Dict[str, PlanOp] = {}
    bucket_order: List[str] = []

    for op in ops:
        if op.non_coalesce:
            # flush pending coalesce first to preserve relative order roughly
            for key in bucket_order:
                out.append(buckets[key])
            buckets.clear()
            bucket_order.clear()
            out.append(op)
            continue
        key = op.coalesce_key()
        if not key:
            raise UpgradePlanError(f"slow op 缺少 coalesce_key: {op.raw!r}")
        if key not in buckets:
            bucket_order.append(key)
        buckets[key] = op

    for key in bucket_order:
        out.append(buckets[key])
    return out


def run_plans(
    repo_root: Path,
    *,
    old_version: str,
    new_version: str,
) -> PlanRunResult:
    """加载、过滤并执行窗口内 plan（Fast 排队 + Slow 合并）。

    幂等约定：
    - Fast ``op_id`` 含 ``plan.id``（天然带版本语义）
    - Slow ``op_id`` 含本次升级 ``new_version``，避免跨大版本「同一 data_key 永不再 renew」
    - ``plan_ids`` 仅在 Fast+Slow 全部成功后写入，避免 Slow 中途崩溃后重跑丢剩余 Slow
    """
    result = PlanRunResult()
    plans = filter_plans_for_upgrade(
        load_all_plans(repo_root), old_version=old_version, new_version=new_version
    )
    if not plans:
        helper.pipeline_step_note("无匹配的语意 upgrade plan")
        return result

    log = load_applied_log(repo_root)
    applied_plans = set(log["plan_ids"])
    applied_ops = set(log["op_ids"])

    all_slow: List[PlanOp] = []
    pending_plan_ids: List[str] = []

    for plan in plans:
        if plan.id in applied_plans:
            result.skipped_plan_ids.append(plan.id)
            helper.pipeline_step_note(f"跳过已应用 plan: {plan.id}")
            continue

        helper.pipeline_step_note(f"执行 plan {plan.id}（→ {plan.to_version}）fast×{len(plan.fast)}")
        for idx, op in enumerate(plan.fast):
            op_id = f"{plan.id}::fast::{idx}::{op.op}"
            if op_id in applied_ops:
                continue
            _run_fast_op(repo_root, op)
            applied_ops.add(op_id)
            result.fast_ops += 1
            log["op_ids"] = sorted(applied_ops)
            save_applied_log(repo_root, log)

        all_slow.extend(plan.slow)
        pending_plan_ids.append(plan.id)

    skip_slow = helper._env_truthy("NTQ_UPDATE_SKIP_SLOW_RENEW")
    if skip_slow:
        helper.pipeline_step_note("跳过 Slow renew（NTQ_UPDATE_SKIP_SLOW_RENEW）")
    else:
        merged = coalesce_slow_ops(all_slow)
        for idx, op in enumerate(merged):
            # 作用域 = 本次升级目标版本；跨次升级同一 key 仍可再 renew
            op_id = slow_op_idempotency_id(new_version, op, idx=idx)
            if op_id in applied_ops:
                continue
            _run_slow_op(repo_root, op)
            applied_ops.add(op_id)
            result.slow_ops += 1
            log["op_ids"] = sorted(applied_ops)
            save_applied_log(repo_root, log)

    # 跳过 Slow 时：仅把「无 slow 的 plan」标为已应用，避免以后永远丢 Slow
    pending_by_id = {p.id: p for p in plans if p.id in pending_plan_ids}
    for pid in pending_plan_ids:
        plan = pending_by_id.get(pid)
        if skip_slow and plan is not None and plan.slow:
            helper.pipeline_step_note(
                f"plan {pid} 含 Slow 且已 SKIP_SLOW_RENEW，不写入 plan_ids（可稍后重跑）"
            )
            continue
        applied_plans.add(pid)
        result.plans_applied.append(pid)
    log["plan_ids"] = sorted(applied_plans)
    log["op_ids"] = sorted(applied_ops)
    save_applied_log(repo_root, log)

    return result


def slow_op_idempotency_id(new_version: str, op: PlanOp, *, idx: int = 0) -> str:
    """Slow 幂等键：含本次升级目标版本。"""
    base = (
        f"slow::{new_version}::{op.coalesce_key()}::{op.op}::"
        f"{'nc' if op.non_coalesce else 'c'}"
    )
    if op.non_coalesce:
        return f"{base}::{idx}"
    return base


def _run_fast_op(repo_root: Path, op: PlanOp) -> None:
    if op.op in ("settings_key_rename", "settings_key_move"):
        src = str(op.raw.get("from") or "").strip()
        dst = str(op.raw.get("to") or "").strip()
        if not src or not dst:
            raise UpgradePlanError(f"{op.op} 需要 from/to")
        _rewrite_settings_files(
            repo_root,
            globs=op.raw.get("globs"),
            mutator=lambda d: _dict_move(d, src, dst, delete_src=(op.op == "settings_key_move" or op.op == "settings_key_rename")),
        )
        return
    if op.op == "settings_key_delete":
        path = str(op.raw.get("path") or op.raw.get("key") or "").strip()
        if not path:
            raise UpgradePlanError("settings_key_delete 需要 path")
        _rewrite_settings_files(
            repo_root,
            globs=op.raw.get("globs"),
            mutator=lambda d: _dict_delete(d, path),
        )
        return
    if op.op == "run_python":
        callable_ref = str(op.raw.get("callable") or "").strip()
        if not callable_ref or ":" not in callable_ref:
            raise UpgradePlanError("run_python 需要 callable: 'module.path:func'")
        mod_name, func_name = callable_ref.split(":", 1)
        mod = importlib.import_module(mod_name.strip())
        fn = getattr(mod, func_name.strip())
        fn(repo_root, dict(op.raw.get("context") or {}))
        return
    raise UpgradePlanError(f"未实现 fast op: {op.op}")


def _run_slow_op(repo_root: Path, op: PlanOp) -> None:
    """终态 renew；拒绝 userspace handler。"""
    from core.modules.data_source import DataSourceManager

    dsm = DataSourceManager()
    if op.op == "renew_data_key":
        key = str(op.raw.get("data_key") or "").strip()
        if not key:
            raise UpgradePlanError("renew_data_key 需要 data_key")
        _assert_not_userspace_source(dsm, key)
        helper.pipeline_step_note(f"Slow renew data_key={key}")
        dsm.renew(table_name=key, force=True)
        return
    if op.op == "renew_table":
        table = str(op.raw.get("update_key") or op.raw.get("table") or "").strip()
        if not table:
            raise UpgradePlanError("renew_table 需要 update_key 或 table")
        _assert_not_userspace_source(dsm, table)
        helper.pipeline_step_note(f"Slow renew table={table}")
        dsm.renew(table_name=table, force=True)
        return
    raise UpgradePlanError(f"未实现 slow op: {op.op}")


def _assert_not_userspace_source(dsm: Any, target: str) -> None:
    """若 mapping / 模块路径落在 userspace，则拒绝自动 renew。"""
    try:
        key = dsm.resolve_renew_target(target)
    except Exception:
        return
    try:
        mappings = dsm._discover_mappings()
        info = mappings.get_handler_info(key) if mappings else None
        blob = json.dumps(info, ensure_ascii=False, default=str) if info is not None else ""
        if "userspace" in blob.replace("\\", "/"):
            raise UpgradePlanError(f"拒绝 renew 用户空间数据源: {target!r}")
        handler_cls = dsm._discover_handler(key, mappings)
        mod = getattr(handler_cls, "__module__", "") or ""
        if "userspace" in mod.replace(".", "/"):
            raise UpgradePlanError(
                f"拒绝 renew 用户空间数据源: {target!r} (module={mod})"
            )
    except UpgradePlanError:
        raise
    except Exception:
        return


def _settings_globs(globs: Any) -> List[str]:
    if isinstance(globs, list) and globs:
        return [str(g) for g in globs]
    return [
        "userspace/strategies/**/settings.py",
        "userspace/extension/**/settings.py",
        "userspace/modules/**/core/**/settings.py",
    ]


def _glob_settings_files(repo_root: Path, globs: Any) -> List[Path]:
    """在真实 userspace 根下展开 glob（支持外置 userspace）。"""
    us_root = helper.resolve_userspace_root(repo_root)
    out: List[Path] = []
    for pattern in _settings_globs(globs):
        pat = pattern.replace("\\", "/")
        if pat.startswith("userspace/"):
            out.extend(sorted(us_root.glob(pat[len("userspace/") :])))
        else:
            out.extend(sorted(repo_root.glob(pat)))
    return out


def _rewrite_settings_files(repo_root: Path, *, globs: Any, mutator) -> None:
    """
    改写 settings。

    - 无 ``settings =``：跳过
    - 非字面量 / 语法错误：跳过并记 note（不连坐整次 plan）；汇总「需人工」
    - 可改写：备份后写入，保留赋值前后文
    """
    manual: List[str] = []
    seen = set()
    for path in _glob_settings_files(repo_root, globs):
        rp = path.resolve()
        if rp in seen or not rp.is_file():
            continue
        seen.add(rp)
        try:
            _rewrite_one_settings_file(repo_root, rp, mutator)
        except UpgradePlanError as exc:
            helper.pipeline_step_note(f"settings 需人工迁移（已跳过）: {exc}")
            manual.append(str(rp))
    if manual:
        helper.pipeline_step_note(
            f"共 {len(manual)} 个 settings 未自动改写，请人工处理"
        )


def _backup_settings_file(repo_root: Path, path: Path) -> Path:
    bundle = helper.update_bundle_dir(repo_root) / "backup" / "settings"
    bundle.mkdir(parents=True, exist_ok=True)
    us_root = helper.resolve_userspace_root(repo_root)
    try:
        rel = path.resolve().relative_to(us_root)
        label = f"userspace__{rel.as_posix()}"
    except ValueError:
        try:
            rel = path.resolve().relative_to(repo_root.resolve())
            label = rel.as_posix()
        except ValueError:
            label = path.name
    dest = bundle / label.replace("/", "__")
    shutil.copy2(path, dest)
    return dest


def _rewrite_one_settings_file(repo_root: Path, path: Path, mutator) -> bool:
    """成功改写返回 True；无 settings 赋值返回 False；不可自动改写抛 UpgradePlanError。"""
    src = path.read_text(encoding="utf-8")
    data, prefix, suffix = _extract_settings_dict(src, path=path)
    if data is None:
        return False
    # LocalizedText 用 repr（loc(...)）比对，避免 __str__ 解析成单语后误判
    before = json.dumps(data, sort_keys=True, default=repr)
    mutator(data)
    after = json.dumps(data, sort_keys=True, default=repr)
    if before == after:
        return False
    _backup_settings_file(repo_root, path)
    body = "settings = " + _format_python_dict(data) + "\n"
    path.write_text(prefix + body + suffix, encoding="utf-8")
    return True


def _extract_settings_dict(
    src: str, *, path: Optional[Path] = None
) -> Tuple[Optional[dict], str, str]:
    """返回 (dict|None, prefix, suffix)。

    支持纯字面量，以及 ``loc(...)``（多语文案标记）。其它 Call / Name 引用仍不可自动改写。
    保留赋值前后文。
    """
    label = str(path) if path else "<settings>"
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        raise UpgradePlanError(f"无法解析 {label}: {exc}") from exc
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            continue
        if node.targets[0].id != "settings":
            continue
        try:
            data = _ast_expr_to_value(node.value)
        except ValueError as exc:
            raise UpgradePlanError(
                f"{label} 的 settings 含无法自动迁移的表达式（{exc}）"
            ) from exc
        if not isinstance(data, dict):
            raise UpgradePlanError(f"{label} 的 settings 不是 dict")
        lines = src.splitlines(keepends=True)
        start_i = (node.lineno - 1) if getattr(node, "lineno", None) else None
        end_i = getattr(node, "end_lineno", None)
        if start_i is None:
            for i, line in enumerate(lines):
                if re.match(r"^settings\s*=", line):
                    start_i = i
                    break
        if start_i is None:
            raise UpgradePlanError(f"{label} 找不到 settings 赋值行")
        if end_i is None:
            end_i = start_i + 1
        prefix = "".join(lines[:start_i])
        suffix = "".join(lines[end_i:])
        return data, prefix, suffix
    return None, src, ""


def _ast_expr_to_value(node: ast.AST) -> Any:
    """把 settings 右侧 AST 收成可 mutate 的 Python 值；``loc(...)`` → LocalizedText。"""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _ast_expr_to_value(node.operand)
        if isinstance(inner, (int, float)):
            return -inner
        raise ValueError(f"unsupported unary - on {type(inner).__name__}")
    if isinstance(node, ast.Dict):
        out: Dict[Any, Any] = {}
        for key_node, value_node in zip(node.keys, node.values, strict=False):
            if key_node is None:
                raise ValueError("dict **unpack unsupported")
            key = _ast_expr_to_value(key_node)
            out[key] = _ast_expr_to_value(value_node)
        return out
    if isinstance(node, ast.List):
        return [_ast_expr_to_value(elt) for elt in node.elts]
    if isinstance(node, ast.Tuple):
        return [_ast_expr_to_value(elt) for elt in node.elts]
    if isinstance(node, ast.Name):
        # 兼容极少见的旧 AST；3.8+ True/False/None 已是 Constant
        if node.id == "True":
            return True
        if node.id == "False":
            return False
        if node.id == "None":
            return None
        raise ValueError(f"name {node.id!r}")
    if isinstance(node, ast.Call):
        return _ast_call_to_value(node)
    raise ValueError(f"{type(node).__name__}")


def _ast_call_to_value(node: ast.Call) -> Any:
    """仅允许 ``loc(...)``；其它 Call 仍视为需人工。"""
    func = node.func
    name: Optional[str] = None
    if isinstance(func, ast.Name):
        name = func.id
    elif isinstance(func, ast.Attribute):
        name = func.attr
    if name != "loc":
        raise ValueError(f"call {name or type(func).__name__!r}")
    if node.args:
        raise ValueError("loc() positional args unsupported")
    kwargs: Dict[str, Any] = {}
    for kw in node.keywords:
        if kw.arg is None:
            raise ValueError("loc() **kwargs unsupported")
        kwargs[kw.arg] = _ast_expr_to_value(kw.value)
    from core.infra.locale.localized_text import loc as make_loc

    return make_loc(**kwargs)


def _format_python_dict(data: dict) -> str:
    """可读的 Python dict 字面量（True/False/None / loc(...)）。"""
    return pprint_python(data)


def pprint_python(obj: Any, indent: int = 0) -> str:
    from core.infra.locale.localized_text import LocalizedText

    sp = "    " * indent
    sp1 = "    " * (indent + 1)
    if isinstance(obj, LocalizedText):
        # LocalizedText.__repr__ → loc(zh_hans=..., en=..., default=...)
        return repr(obj)
    if isinstance(obj, dict):
        if not obj:
            return "{}"
        parts = ["{\n"]
        for k, v in obj.items():
            parts.append(f"{sp1}{repr(k)}: {pprint_python(v, indent + 1)},\n")
        parts.append(f"{sp}}}")
        return "".join(parts)
    if isinstance(obj, list):
        if not obj:
            return "[]"
        parts = ["[\n"]
        for v in obj:
            parts.append(f"{sp1}{pprint_python(v, indent + 1)},\n")
        parts.append(f"{sp}]")
        return "".join(parts)
    if obj is True:
        return "True"
    if obj is False:
        return "False"
    if obj is None:
        return "None"
    return repr(obj)


def _dict_delete(data: dict, dotted: str) -> None:
    keys = dotted.split(".")
    cur: Any = data
    for k in keys[:-1]:
        if not isinstance(cur, dict) or k not in cur:
            return
        cur = cur[k]
    if isinstance(cur, dict):
        cur.pop(keys[-1], None)


def _dict_move(data: dict, src: str, dst: str, *, delete_src: bool) -> None:
    val = _dict_get(data, src)
    if val is None and not _dict_has(data, src):
        return
    _dict_set(data, dst, val)
    if delete_src:
        _dict_delete(data, src)


def _dict_has(data: dict, dotted: str) -> bool:
    cur: Any = data
    for k in dotted.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return False
        cur = cur[k]
    return True


def _dict_get(data: dict, dotted: str) -> Any:
    cur: Any = data
    for k in dotted.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def _dict_set(data: dict, dotted: str, value: Any) -> None:
    keys = dotted.split(".")
    cur: Any = data
    for k in keys[:-1]:
        nxt = cur.get(k)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[k] = nxt
        cur = nxt
    cur[keys[-1]] = value
