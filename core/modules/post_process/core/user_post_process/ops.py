"""Userspace Adapter / PostProcessor 脚手架与校验（域逻辑；信道只传参）。"""

from __future__ import annotations

import ast
import json
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List

from core.infra.module_manager import (
    CONTENT_KIND_POST_PROCESS_ADAPTERS,
    CONTENT_KIND_POST_PROCESS_PROCESSORS,
    ModuleManager,
)
from core.infra.module_manager.core.content_roots import relative_userspace_path
from core.infra.project_context import ProjectContext
from core.modules.post_process.core.adapter_loader import AdapterLoader
from core.modules.post_process.core.post_processor_loader import PostProcessorLoader

_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "README.md")
_PATH_SEGMENT_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*$")
KEY_RULE = "每段以字母开头，仅含字母、数字、下划线；勿用 _ 开头"
_MODULE_REQUIRED = (
    "必须指定 module（启用的 custom 模块名）。"
    "见 docs/backlog/user_extensibility/CUSTOM_MODULE_CONTENT.md"
)


class UserPostProcessOps:
    """adapters/_template/empty_adapter + post_processors/_template；发现即注册。"""

    # ------------------------------------------------------------------
    # Adapter
    # ------------------------------------------------------------------

    @classmethod
    def scaffold_adapter(
        cls,
        *,
        name: str,
        module: str,
        display_name: str = "",
    ) -> Dict[str, Any]:
        parsed = cls._normalize_key(name)
        if isinstance(parsed, dict):
            return parsed
        write = cls._write_root(CONTENT_KIND_POST_PROCESS_ADAPTERS, module)
        if isinstance(write, dict):
            return write

        root = write.path
        dest = (root / parsed).resolve()
        relative = relative_userspace_path(dest)
        if not dest.is_relative_to(root) or dest == root:
            return {"ok": False, "error": f"路径非法: {parsed}"}
        if dest.exists():
            return {"ok": False, "error": f"目标已存在: {relative}"}

        template = ProjectContext.path.get_adapter_scaffold_template()
        if not template.is_dir():
            return {
                "ok": False,
                "error": "Adapter 模板不存在: system/templates/post_process/empty_adapter",
            }

        class_name = cls._adapter_class_name(parsed)
        title = str(display_name or "").strip() or parsed
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(template, dest, ignore=_IGNORE)
            cls._rewrite_adapter_placeholders(
                dest, class_name=class_name, display_name=title
            )
        except OSError as exc:
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            return {"ok": False, "error": f"无法创建 adapter 目录: {exc}"}
        except ValueError as exc:
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            return {"ok": False, "error": str(exc)}

        return {
            "ok": True,
            "name": parsed,
            "module": write.module,
            "path": relative,
            "adapter_class": class_name,
            "files": ["adapter.py", "settings.py"],
            "note": (
                f"已生成 Adapter 骨架（{class_name}）。"
                "接着 write_user_adapter_files，再 validate_user_adapter；"
                "要用扫描后处理还需 scaffold/write post_processor 并 is_enabled。"
            ),
        }

    @classmethod
    def write_adapter_files(
        cls,
        *,
        name: str,
        adapter_py: str = "",
        settings_py: str = "",
    ) -> Dict[str, Any]:
        parsed = cls._normalize_key(name)
        if isinstance(parsed, dict):
            return parsed
        dest = AdapterLoader.adapter_directory(parsed)
        if dest is None or not dest.is_dir():
            return {
                "ok": False,
                "error": (
                    f"adapter 不存在: {parsed}。"
                    "请先 scaffold_user_adapter(module=…)"
                ),
            }
        relative = relative_userspace_path(dest)
        if parsed.startswith("_"):
            return {"ok": False, "error": f"拒绝写入模板/私有目录: {relative}"}
        adapter_body = str(adapter_py or "")
        settings_body = str(settings_py or "")
        if not adapter_body.strip() and not settings_body.strip():
            return {"ok": False, "error": "至少提供 adapter_py、settings_py 之一"}

        written: List[str] = []
        try:
            if adapter_body.strip():
                syntax = cls._syntax_error(adapter_body, "adapter.py")
                if syntax:
                    return {"ok": False, "name": parsed, "error": syntax}
                lint = cls._adapter_source_lint(adapter_body)
                if lint:
                    return {"ok": False, "name": parsed, "error": lint}
                (dest / "adapter.py").write_text(
                    adapter_body if adapter_body.endswith("\n") else adapter_body + "\n",
                    encoding="utf-8",
                )
                written.append("adapter.py")
            if settings_body.strip():
                syntax = cls._syntax_error(settings_body, "settings.py")
                if syntax:
                    return {"ok": False, "name": parsed, "error": syntax}
                if "settings" not in settings_body and "config" not in settings_body:
                    return {
                        "ok": False,
                        "name": parsed,
                        "error": "settings.py 须含 settings 或 config 字典。文件没有被改。",
                    }
                (dest / "settings.py").write_text(
                    settings_body
                    if settings_body.endswith("\n")
                    else settings_body + "\n",
                    encoding="utf-8",
                )
                written.append("settings.py")
        except OSError:
            return {"ok": False, "error": f"无法写入 {relative}"}

        return {
            "ok": True,
            "name": parsed,
            "path": relative,
            "files": written,
            "note": "文件已覆盖。接着 validate_user_adapter。",
        }

    @classmethod
    def validate_adapter(cls, *, name: str) -> Dict[str, Any]:
        parsed = cls._normalize_key(name)
        if isinstance(parsed, dict):
            return parsed
        dest = AdapterLoader.adapter_directory(parsed)
        if dest is None:
            return {
                "ok": False,
                "name": parsed,
                "errors": [f"未发现 adapter: {parsed}"],
            }
        relative = relative_userspace_path(dest)
        adapter_file = dest / "adapter.py"
        if not adapter_file.is_file():
            return {
                "ok": False,
                "name": parsed,
                "errors": [f"缺少 adapter.py: {relative}"],
            }

        errors: List[str] = []
        try:
            source = adapter_file.read_text(encoding="utf-8")
            ast.parse(source, filename="adapter.py")
            lint = cls._adapter_source_lint(source)
            if lint:
                errors.append(lint)
        except SyntaxError as exc:
            errors.append(f"adapter.py 语法错误: 第 {exc.lineno or '?'} 行: {exc.msg}")
        except Exception as exc:
            errors.append(f"无法读取 adapter.py: {exc}")

        if errors:
            return {"ok": False, "name": parsed, "errors": cls._unique(errors)}

        from core.modules.post_process.core.adapter_validator import AdapterValidator

        ok, err = AdapterValidator.validate(parsed)
        if not ok:
            return {
                "ok": False,
                "name": parsed,
                "errors": [err or "AdapterValidator 失败"],
            }
        return {
            "ok": True,
            "name": parsed,
            "path": relative,
            "note": "校验通过。可在 post_processor.json 的 adapters 中引用。",
        }

    # ------------------------------------------------------------------
    # PostProcessor
    # ------------------------------------------------------------------

    @classmethod
    def scaffold_post_processor(
        cls,
        *,
        key: str,
        module: str,
        name: str = "",
        adapter_name: str = "",
        is_enabled: bool = False,
    ) -> Dict[str, Any]:
        parsed = cls._normalize_key(key)
        if isinstance(parsed, dict):
            return parsed

        write = cls._write_root(CONTENT_KIND_POST_PROCESS_PROCESSORS, module)
        if isinstance(write, dict):
            return write
        root = write.path
        dest = (root / parsed).resolve()
        relative = relative_userspace_path(dest)
        if not dest.is_relative_to(root) or dest == root:
            return {"ok": False, "error": f"路径非法: {parsed}"}
        if dest.exists() or (root / f"{parsed}.json").exists():
            return {"ok": False, "error": f"目标已存在: {relative}"}

        template = (
            ProjectContext.path.get_post_processor_scaffold_template()
            / "post_processor.json"
        )
        if not template.is_file():
            return {
                "ok": False,
                "error": (
                    "PostProcessor 模板不存在: "
                    "system/templates/post_process/empty_post_processor"
                ),
            }

        title = str(name or "").strip() or parsed
        adapter_ref = str(adapter_name or "").strip()
        try:
            dest.mkdir(parents=True, exist_ok=False)
            raw = json.loads(template.read_text(encoding="utf-8")) or {}
            if not isinstance(raw, dict):
                raw = {}
            raw["key"] = parsed
            raw["name"] = title
            raw["is_enabled"] = bool(is_enabled)
            if adapter_ref:
                raw["adapters"] = {adapter_ref: {"config": {}}}
            else:
                raw.setdefault("adapters", {})
            out_path = dest / "post_processor.json"
            out_path.write_text(
                json.dumps(raw, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            return {"ok": False, "error": f"无法创建 post_processor: {exc}"}
        except json.JSONDecodeError as exc:
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            return {"ok": False, "error": f"模板 JSON 无效: {exc}"}

        return {
            "ok": True,
            "key": parsed,
            "module": write.module,
            "path": relative,
            "files": ["post_processor.json"],
            "is_enabled": bool(is_enabled),
            "note": (
                "已生成 PostProcessor 骨架（默认 is_enabled=false）。"
                "接着 write_user_post_processor 挂 adapters，再 validate_user_post_processor。"
            ),
        }

    @classmethod
    def write_post_processor(
        cls,
        *,
        key: str,
        json_body: str = "",
    ) -> Dict[str, Any]:
        parsed = cls._normalize_key(key)
        if isinstance(parsed, dict):
            return parsed
        existing = PostProcessorLoader.resolve_path(parsed)
        if existing is None:
            return {
                "ok": False,
                "key": parsed,
                "error": (
                    f"post_processor 不存在: {parsed}。"
                    "请先 scaffold_user_post_processor(module=…)"
                ),
            }
        if existing.is_file() and existing.parent.name == parsed:
            dest_dir = existing.parent
        elif existing.is_file():
            dest_dir = existing.parent / parsed
        else:
            dest_dir = existing
        relative = relative_userspace_path(dest_dir)
        body = str(json_body or "")
        if not body.strip():
            return {"ok": False, "error": "必须提供 json_body"}

        try:
            raw = json.loads(body)
        except json.JSONDecodeError as exc:
            return {"ok": False, "key": parsed, "error": f"JSON 解析失败: {exc}"}
        if not isinstance(raw, dict):
            return {"ok": False, "key": parsed, "error": "JSON 根须为对象"}

        raw["key"] = parsed
        if "adapters" not in raw or not isinstance(raw.get("adapters"), dict):
            return {
                "ok": False,
                "key": parsed,
                "error": "须含 adapters 对象（可先为空 dict）。文件没有被改。",
            }

        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            path = dest_dir / "post_processor.json"
            path.write_text(
                json.dumps(raw, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            return {"ok": False, "error": f"无法写入 {relative}: {exc}"}

        return {
            "ok": True,
            "key": parsed,
            "path": relative,
            "files": ["post_processor.json"],
            "note": "JSON 已覆盖（key 已对齐目录）。接着 validate_user_post_processor。",
        }

    @classmethod
    def validate_post_processor(cls, *, key: str) -> Dict[str, Any]:
        parsed = cls._normalize_key(key)
        if isinstance(parsed, dict):
            return parsed
        from core.modules.post_process.core.post_processor_validator import (
            PostProcessorValidator,
        )

        ok, err = PostProcessorValidator.validate(parsed)
        if not ok:
            return {
                "ok": False,
                "key": parsed,
                "errors": [err or "PostProcessorValidator 失败"],
            }
        found = PostProcessorLoader.resolve_path(parsed)
        path = (
            relative_userspace_path(found.parent if found.parent.name == parsed else found)
            if found is not None
            else parsed
        )
        return {
            "ok": True,
            "key": parsed,
            "path": path,
            "note": "校验通过。is_enabled=true 时扫描结束后会自动跑。",
        }

    @classmethod
    def describe_adapter(cls, *, name: str) -> Dict[str, Any]:
        parsed = cls._normalize_key(name)
        if isinstance(parsed, dict):
            return parsed
        from core.modules.post_process import PostProcess

        summary = PostProcess.summarize_adapter(parsed)
        if not summary:
            return {"ok": False, "error": f"未发现 adapter: {parsed}"}
        return {"ok": True, "adapter": summary}

    @classmethod
    def describe_post_processor(cls, *, key: str) -> Dict[str, Any]:
        parsed = cls._normalize_key(key)
        if isinstance(parsed, dict):
            return parsed
        from core.modules.post_process import PostProcess

        summary = PostProcess.summarize_post_processor(parsed)
        if not summary:
            return {"ok": False, "error": f"未发现 post_processor: {parsed}"}
        return {"ok": True, "post_processor": summary}

    @classmethod
    def list_adapter_summaries(cls) -> Dict[str, Any]:
        from core.modules.post_process import PostProcess

        try:
            rows = PostProcess.list_adapter_summaries()
        except Exception as exc:
            return {"ok": False, "error": f"无法列出 adapters: {exc}"}
        return {"ok": True, "adapters": rows, "count": len(rows)}

    @classmethod
    def list_post_processor_summaries(cls) -> Dict[str, Any]:
        from core.modules.post_process import PostProcess

        try:
            rows = PostProcess.list_post_processor_summaries()
        except Exception as exc:
            return {"ok": False, "error": f"无法列出 post_processors: {exc}"}
        return {"ok": True, "post_processors": rows, "count": len(rows)}

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    @classmethod
    def _write_root(cls, kind: str, module: str):
        """解析脚手架写根；失败返回 ``{ok: False, error}``。"""
        if not str(module or "").strip():
            return {"ok": False, "error": _MODULE_REQUIRED}
        try:
            return ModuleManager.resolve_content_write_root(kind, module)
        except ValueError as exc:
            code = str(exc)
            messages = {
                "module_required": _MODULE_REQUIRED,
                "module_not_found": f"模块不存在: {module}",
                "module_not_custom_code": f"不是可写的 custom 代码模块: {module}",
                "module_not_active": f"模块未启用或不健康: {module}",
            }
            return {"ok": False, "error": messages.get(code, code)}

    @classmethod
    def is_valid_folder_key(cls, relative_path: str) -> bool:
        text = str(relative_path or "").strip().strip("/")
        if not text or text.startswith("_") or "/" in text or "\\" in text:
            return False
        return bool(_PATH_SEGMENT_RE.match(text))

    @classmethod
    def _normalize_key(cls, key: str) -> str | Dict[str, Any]:
        text = str(key or "").strip().strip("/")
        if not text:
            return {"ok": False, "error": "key 不能为空"}
        if not cls.is_valid_folder_key(text):
            return {"ok": False, "error": f"名称不合法：{text}。{KEY_RULE}（单段，无斜杠）"}
        return text

    @staticmethod
    def _adapter_class_name(name: str) -> str:
        parts = [p for p in re.split(r"[^a-zA-Z0-9]+", name) if p]
        if not parts:
            return "CustomAdapter"
        return "".join(p[:1].upper() + p[1:] for p in parts) + "Adapter"

    @classmethod
    def _rewrite_adapter_placeholders(
        cls, dest: Path, *, class_name: str, display_name: str
    ) -> None:
        adapter = dest / "adapter.py"
        settings = dest / "settings.py"
        if not adapter.is_file():
            raise ValueError("模板复制后缺少 adapter.py")
        text = adapter.read_text(encoding="utf-8")
        if "EmptyAdapter" not in text:
            raise ValueError("模板 adapter.py 缺少 EmptyAdapter 占位")
        adapter.write_text(text.replace("EmptyAdapter", class_name), encoding="utf-8")
        if settings.is_file():
            s = settings.read_text(encoding="utf-8")
            name_inner = str(display_name).replace("\\", "\\\\").replace('"', '\\"')
            s, n = re.subn(
                r'("display_name"\s*:\s*")[^"]*(")',
                lambda m, inner=name_inner: m.group(1) + inner + m.group(2),
                s,
                count=1,
            )
            if n != 1:
                s, n = re.subn(
                    r'("display_name"\s*:\s*)loc\([^)]*\)',
                    lambda m, inner=name_inner: m.group(1) + '"' + inner + '"',
                    s,
                    count=1,
                )
            if n == 1:
                settings.write_text(s, encoding="utf-8")

    @classmethod
    def _adapter_source_lint(cls, body: str) -> str:
        if "BaseAdapter" not in body:
            return "adapter.py 须继承 BaseAdapter。文件没有被改。"
        if "class " not in body:
            return "adapter.py 缺少类定义。文件没有被改。"
        if re.search(r"\bdef\s+run\s*\(", body) is None:
            return "adapter.py 须实现 run(...)。文件没有被改。"
        return ""

    @staticmethod
    def _syntax_error(body: str, label: str) -> str:
        try:
            ast.parse(body, filename=label)
        except SyntaxError as exc:
            return f"{label} 语法错误: 第 {exc.lineno or '?'} 行: {exc.msg}"
        return ""

    @staticmethod
    def _unique(items: List[str]) -> List[str]:
        seen: set[str] = set()
        out: List[str] = []
        for item in items:
            if item and item not in seen:
                seen.add(item)
                out.append(item)
        return out
