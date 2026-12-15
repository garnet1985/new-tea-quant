"""Strategy 用例：scaffold / apply_settings_patch / validate_artifact。"""

from __future__ import annotations

import ast
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List

from core.infra.project_context import ProjectContext
from core.infra.utils import Utils

_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
_CONTRACTS = (
    "from core.modules.strategy.contracts import Records, StrategyContext, StrategyHooks"
)


class StrategyArtifactOps:
    """userspace 策略制品编排；信道只传参。"""

    @classmethod
    def scaffold_from_template(cls, raw_path: str) -> Dict[str, Any]:
        try:
            dest, key = cls._resolve_dest(raw_path)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

        template = ProjectContext.path.get_strategy_scaffold_template().resolve()
        if not template.is_dir():
            return {
                "ok": False,
                "error": "策略模板不存在: system/templates/strategies/empty_strategy",
            }
        if dest.exists():
            return {"ok": False, "error": f"目标已存在: {dest}"}

        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(template, dest, ignore=_IGNORE)
            settings = dest / "settings.py"
            cls._enable_in_settings(settings)
            Utils.source.write_settings_meta_key(settings, key)
        except OSError as exc:
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            return {"ok": False, "error": f"无法创建策略目录: {exc}"}
        except ValueError as exc:
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            return {"ok": False, "error": str(exc)}

        relative = f"strategies/{key}"
        return {
            "ok": True,
            "key": key,
            "path": relative,
            "dest": str(dest),
            "meta_key": key,
            "files": ["strategy.py", "settings.py"],
            "note": f"仍是空模板，meta.key 已写成 {key}",
        }

    @classmethod
    def apply_settings_patch(
        cls,
        *,
        key: str,
        strategy_py: str = "",
        settings_py: str = "",
        attribution_py: str = "",
    ) -> Dict[str, Any]:
        try:
            folder, relative = cls._folder_for_key(key)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        if not folder.is_dir():
            return {
                "ok": False,
                "error": f"策略不存在: {relative}。请先 scaffold_from_template",
            }

        if not any(
            str(x or "").strip() for x in (strategy_py, settings_py, attribution_py)
        ):
            return {
                "ok": False,
                "error": "至少提供 strategy_py、settings_py、attribution_py 之一",
            }

        written: List[str] = []
        try:
            if str(strategy_py or "").strip():
                body = cls.normalize_strategy_source(strategy_py)
                sig = cls.lint_strategy_hooks_source(body)
                if sig:
                    return {"ok": False, "key": key, "error": sig}
                (folder / "strategy.py").write_text(body, encoding="utf-8")
                written.append("strategy.py")
            if str(settings_py or "").strip():
                shape = cls._settings_shape_error(settings_py)
                if shape:
                    return {"ok": False, "key": key, "error": shape}
                merged = cls.merge_settings_text(
                    folder / "settings.py", settings_py
                )
                (folder / "settings.py").write_text(merged, encoding="utf-8")
                written.append("settings.py")
            if str(attribution_py or "").strip():
                shape = cls._attribution_shape_error(attribution_py)
                if shape:
                    return {"ok": False, "key": key, "error": shape}
                text = Utils.source.coerce_json_literals(attribution_py)
                (folder / "attribution.py").write_text(
                    text if text.endswith("\n") else text + "\n",
                    encoding="utf-8",
                )
                written.append("attribution.py")
        except OSError:
            return {"ok": False, "error": f"无法写入 {relative} 下的策略文件"}

        return {
            "ok": True,
            "key": key,
            "path": relative,
            "files": written,
            "note": "文件已覆盖。接着 validate_artifact，通过之前不要跑回测。",
        }

    @classmethod
    def write_rolling(
        cls,
        *,
        key: str,
        rolling_py: str,
    ) -> Dict[str, Any]:
        """覆盖策略目录 ``rolling.py``（须含 ``rolling = { windows: [...] }``）。"""
        try:
            folder, relative = cls._folder_for_key(key)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        if not folder.is_dir():
            return {
                "ok": False,
                "error": f"策略不存在: {relative}。请先 scaffold_from_template",
            }
        body = str(rolling_py or "")
        if not body.strip():
            return {"ok": False, "error": "必须提供 rolling_py"}
        shape = cls._rolling_shape_error(body)
        if shape:
            return {"ok": False, "key": key, "error": shape}
        try:
            text = Utils.source.coerce_json_literals(body)
            (folder / "rolling.py").write_text(
                text if text.endswith("\n") else text + "\n",
                encoding="utf-8",
            )
        except OSError:
            return {"ok": False, "error": f"无法写入 {relative}/rolling.py"}
        return {
            "ok": True,
            "key": key,
            "path": relative,
            "files": ["rolling.py"],
            "note": "rolling.py 已覆盖。接着 validate_user_rolling，通过后再 start_rolling。",
        }

    @classmethod
    def validate_rolling(cls, *, key: str) -> Dict[str, Any]:
        """校验策略目录 rolling.py 窗口列表；不跑批。"""
        from core.modules.strategy.core.engines.rolling.config import (
            load_rolling_windows,
        )

        try:
            folder, relative = cls._folder_for_key(key)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        path = folder / "rolling.py"
        if not path.is_file():
            return {
                "ok": False,
                "key": key,
                "errors": [f"缺少 rolling.py: {relative}"],
            }
        try:
            windows = load_rolling_windows(folder, strategy_key=Path(key).name)
        except Exception as exc:
            return {"ok": False, "key": key, "errors": [str(exc)]}
        return {
            "ok": True,
            "key": key,
            "path": relative,
            "window_count": len(windows),
            "windows": [dict(w) for w in windows],
            "note": "窗口校验通过。须三层回测齐全后再 start_rolling。",
        }

    @classmethod
    def validate_artifact(cls, *, key: str) -> Dict[str, Any]:

        try:
            folder, relative = cls._folder_for_key(key)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

        strategy_file = folder / "strategy.py"
        settings_file = folder / "settings.py"
        if not strategy_file.is_file() or not settings_file.is_file():
            return {
                "ok": False,
                "key": key,
                "errors": [f"策略文件不齐: {relative}。需要 strategy.py 和 settings.py"],
            }

        errors: List[str] = []
        for label, path in (("strategy.py", strategy_file), ("settings.py", settings_file)):
            syntax = Utils.source.syntax_error_file(path, label)
            if syntax:
                errors.append(syntax)
        if errors:
            return {"ok": False, "key": key, "errors": errors}

        settings = cls._load_settings(settings_file)
        if isinstance(settings, dict):
            meta = settings.get("meta")
            meta_key = ""
            if isinstance(meta, dict):
                meta_key = str(meta.get("key") or "").strip()
            if not meta_key:
                errors.append("settings 缺少 meta.key")
            elif not cls._meta_key_aligned(meta_key, key, folder):
                leaf = Path(str(key).replace("\\", "/")).name
                errors.append(
                    f"meta.key={meta_key!r} 无法标识本策略"
                    f"（请求 {key}，目录叶名 {leaf}）。"
                    f"meta.key 应等于目录名/叶名，或经发现解析到同一文件夹"
                )
            if settings.get("is_enabled") is not True:
                errors.append("is_enabled 必须为 True，否则不能回测")
            # 与发现层 DiscoveredStrategy 对齐：缺这些则 find/start 必失败，
            # 不能只靠 hooks/语法绿灯误导 agent 去 start_*。
            simulation = settings.get("simulation")
            if not isinstance(simulation, dict):
                errors.append("settings 缺少 simulation（须为 dict）")
            else:
                execution = simulation.get("execution")
                if not isinstance(execution, dict):
                    errors.append("settings.simulation.execution 须为 dict")
                elif execution.get("mode") not in ("entity_based", "slice_based"):
                    errors.append(
                        "settings.simulation.execution.mode 须为 "
                        "entity_based 或 slice_based"
                    )
            data = settings.get("data")
            if isinstance(data, dict):
                base = data.get("base")
                if isinstance(base, dict) and not str(base.get("data_key") or "").strip():
                    errors.append("settings.data.base 缺少 data_key")
            else:
                errors.append("settings 缺少 data（须为 dict）")
        else:
            errors.append(
                Utils.source.scrub_path(f"无法加载settings.py: {settings}", folder, relative)
            )

        hooks_error, hooks_name = cls._hooks_status(folder, key)
        if hooks_error:
            errors.append(hooks_error)
        bar_access = cls._bar_attribute_access(strategy_file)
        if bar_access:
            errors.append(bar_access)

        # 与开跑同一套：StrategySettings.to_usable（抓住 goal.ratio / indicators 等）
        if isinstance(settings, dict) and not errors:
            try:
                from core.modules.strategy.core.engines.shared.services.strategy_settings.strategy_settings import (
                    StrategySettings,
                )

                StrategySettings.to_usable(settings)
            except ValueError as exc:
                errors.append(str(exc))
            except Exception as exc:
                errors.append(f"settings 可用性校验异常: {exc}")

        if errors:
            return {"ok": False, "key": key, "errors": Utils.source.unique(errors)}
        return {
            "ok": True,
            "key": key,
            "path": relative,
            "hooks_class": hooks_name,
            "is_enabled": True,
        }

    @classmethod
    def normalize_strategy_source(cls, body: str) -> str:
        lines = [line for line in body.splitlines() if "import StrategyHooks" not in line]
        if not any(line.strip() == _CONTRACTS for line in lines):
            insert_at = 0
            for index, line in enumerate(lines):
                if line.startswith("from __future__"):
                    insert_at = index + 1
            lines.insert(insert_at, _CONTRACTS)
        return "\n".join(lines).strip() + "\n"

    @classmethod
    def lint_strategy_hooks_source(cls, body: str) -> str:
        text = str(body or "")
        if "def is_opportunity(self, ctx" in text and "records" in text:
            return ""
        return (
            "is_opportunity 必须写成 def is_opportunity(self, ctx: StrategyContext, records: Records) -> bool。"
            "用 records.last(2)，字段用 dict.get，不要自己构造 Records。文件没有被改。"
        )

    @classmethod
    def merge_settings_text(cls, path: Path, body: str) -> str:
        incoming = Utils.source.coerce_json_literals(body)
        new_settings = Utils.source.dict_after(incoming, "settings")
        old_settings = Utils.source.dict_after(
            path.read_text(encoding="utf-8") if path.is_file() else "",
            "settings",
        )
        if not isinstance(new_settings, dict):
            return incoming
        if not isinstance(old_settings, dict):
            rendered = new_settings
        else:
            rendered = dict(old_settings)
            rendered.update(new_settings)
        if rendered.get("is_enabled") is not True:
            rendered["is_enabled"] = True
        data = rendered.get("data")
        base = data.get("base") if isinstance(data, dict) else None
        if isinstance(base, dict) and base.get("data_key") == "stock.kline.daily":
            simulation = rendered.setdefault("simulation", {})
            if isinstance(simulation, dict):
                execution = simulation.setdefault("execution", {})
                if isinstance(execution, dict):
                    execution["mode"] = "entity_based"
            if isinstance(data, dict) and "min_required_records" not in data:
                data["min_required_records"] = 60
        return "settings = " + Utils.source.python_literal(rendered) + "\n"

    @classmethod
    def _resolve_dest(cls, raw_path: str) -> tuple[Path, str]:
        from core.modules.strategy import Strategy

        return Utils.source.resolve_child(
            raw_path,
            ProjectContext.path.get_strategies_root(),
            valid=Strategy.is_valid_path,
        )

    @classmethod
    def _folder_for_key(cls, key: str) -> tuple[Path, str]:
        text = str(key or "").strip().strip("/")
        if not text:
            raise ValueError("key 不能为空")
        from core.modules.strategy import Strategy

        if not Strategy.is_valid_path(text):
            raise ValueError(f"目录名不合法：{text}")
        try:
            folder = Strategy.resolve_folder(text)
            path_id = Strategy.resolve_path(text)
            return folder, f"strategies/{path_id}"
        except (FileNotFoundError, ValueError, OSError):
            root = ProjectContext.path.get_strategies_root().resolve()
            dest = (root / text).resolve()
            if not dest.is_relative_to(root):
                raise ValueError(f"目录名不合法：{text}") from None
            return dest, f"strategies/{text}"

    @classmethod
    def _enable_in_settings(cls, settings_file: Path) -> None:
        from .settings_enabled import set_is_enabled_in_settings_py

        set_is_enabled_in_settings_py(settings_file, True)

    @classmethod
    def set_is_enabled(cls, key: str, enabled: bool) -> None:
        """按 ``meta.key`` / path 定位 ``settings.py`` 并改写 ``is_enabled``。"""
        from .settings_enabled import set_is_enabled_in_settings_py

        folder, _relative = cls._folder_for_key(str(key or "").strip())
        set_is_enabled_in_settings_py(folder / "settings.py", bool(enabled))

    @classmethod
    @classmethod
    def _meta_key_aligned(cls, meta_key: str, parsed: str, folder: Path) -> bool:
        from core.modules.strategy import Strategy

        needle = str(parsed or "").replace("\\", "/").strip().strip("/")
        leaf = Path(needle).name if needle else ""
        if meta_key in {needle, leaf}:
            return True
        try:
            return Strategy.resolve_folder(meta_key).resolve() == folder.resolve()
        except (FileNotFoundError, ValueError, OSError):
            return False

    @classmethod
    def _hooks_status(cls, folder: Path, key: str) -> tuple[str, str]:
        from core.modules.strategy import Strategy
        from core.modules.strategy.contracts import StrategyHooks

        loaded = Strategy.load_hooks_class(folder, key)
        if loaded is None:
            return cls._hooks_exception(folder, key), ""
        hooks_name, hooks_class = loaded[1], loaded[3]
        if not issubclass(hooks_class, StrategyHooks) or hooks_class is StrategyHooks:
            return "strategy.py 的公开类必须继承 StrategyHooks", ""
        pending = sorted(getattr(hooks_class, "__abstractmethods__", ()))
        if pending:
            return "未实现钩子: " + "、".join(pending), ""
        return "", hooks_name

    @classmethod
    def _hooks_exception(cls, folder: Path, key: str) -> str:
        path = folder / "strategy.py"
        try:
            source = path.read_text(encoding="utf-8")
            compiled = compile(source, "strategy.py", "exec")
            namespace: Dict[str, Any] = {
                "__name__": f"_ntq_validate_strategy_{key.replace('/', '_')}"
            }
            exec(compiled, namespace, namespace)
        except Exception as exc:
            return f"无法加载 strategy.py: {exc}"
        return "strategy.py 缺少继承 StrategyHooks 的公开类"

    @staticmethod
    def _bar_attribute_access(path: Path) -> str:
        try:
            source = path.read_text(encoding="utf-8")
        except OSError:
            return ""
        if "len(records)" in source or "len( records )" in source:
            return (
                "Records 没有 len()。"
                "条数门槛用 settings.data.min_required_records；"
                "序列用 records.series() / records.field()，"
                "Series.at(字段, 下标) / mean_of(字段, n)，禁止 len(records) 或 at(-1)。"
            )
        if re.search(r"\.at\(\s*-\s*\d+", source) or re.search(
            r"\.mean_of\(\s*-\s*\d+", source
        ):
            return (
                "Series.at / mean_of 第一个参数是字段名（如 \"close\"），"
                "不是下标。正确：s.at(\"close\")、s.mean_of(\"amount\", 20)。"
            )
        if ".macd_" in source or ".get(" not in source and "records.last" in source:
            return 'K 线是 dict。用 bar.get("字段")，不要写成 bar.字段'
        return ""

    @classmethod
    def _settings_shape_error(cls, body: str) -> str:
        if Utils.source.dict_after(Utils.source.coerce_json_literals(body), "settings") is None:
            return (
                "settings.py 必须是 Python，以 settings = { 开头。"
                "布尔写 True / False。不要写 YAML。"
                "至少包含 is_enabled、meta.key、data.base。"
                "文件没有被改。"
            )
        return ""

    @classmethod
    def _attribution_shape_error(cls, body: str) -> str:
        text = Utils.source.coerce_json_literals(body)
        if "attribution" not in text or "{" not in text:
            return "attribution.py 须含 attribution = { ... }。文件没有被改。"
        marker = text.find("attribution")
        start = text.find("{", marker)
        if start < 0:
            return "attribution.py 须含 attribution = { ... }。文件没有被改。"
        try:
            value = ast.literal_eval(text[start:])
        except (SyntaxError, ValueError):
            return "attribution.py 无法解析为字典。文件没有被改。"
        if not isinstance(value, dict):
            return "attribution 必须是字典。文件没有被改。"
        return ""

    @classmethod
    def _rolling_shape_error(cls, body: str) -> str:
        text = Utils.source.coerce_json_literals(body)
        syntax = Utils.source.syntax_error(text, "rolling.py")
        if syntax:
            return syntax
        if "rolling" not in text or "{" not in text:
            return (
                "rolling.py 须含 rolling = { \"windows\": [{\"start\": \"...\", \"end\": \"...\"}] }。"
                "文件没有被改。"
            )
        marker = text.find("rolling")
        start = text.find("{", marker)
        if start < 0:
            return "rolling.py 须含 rolling = { ... }。文件没有被改。"
        try:
            value = ast.literal_eval(text[start:])
        except (SyntaxError, ValueError):
            return "rolling.py 无法解析为字典。文件没有被改。"
        if not isinstance(value, dict):
            return "rolling 必须是字典。文件没有被改。"
        windows = value.get("windows")
        if not isinstance(windows, list) or not windows:
            return "rolling.windows 须为非空 list。文件没有被改。"
        return ""

    @staticmethod
    def _load_settings(path: Path) -> Dict[str, Any] | str:
        try:
            from core.modules.strategy.core.services.package.settings_loader import (
                load_settings_dict_from_folder,
            )

            loaded = load_settings_dict_from_folder(path.parent)
        except Exception as exc:
            return str(exc)
        if not isinstance(loaded, dict):
            return "settings 不是 dict"
        return loaded
