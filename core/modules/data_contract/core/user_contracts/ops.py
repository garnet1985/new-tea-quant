"""Userspace 数据契约脚手架 / 写文件 / data_keys / 校验（域逻辑；信道只传参）。"""

from __future__ import annotations

import ast
import importlib.util
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.infra.module_manager import CONTENT_KIND_DATA_CONTRACT, ModuleManager
from core.infra.module_manager.core.content_roots import relative_userspace_path
from core.infra.project_context import ProjectContext

_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "README.md")
_PATH_SEGMENT_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*$")
_DATA_KEY_RE = re.compile(r"^[a-z][a-z0-9]*(?:\.[a-z][a-z0-9_]*)+$")
_CONST_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def _loc_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        return str(value.get("zh_hans") or value.get("default") or value.get("en") or "").strip()
    zh = getattr(value, "zh_hans", None)
    if isinstance(zh, str) and zh.strip():
        return zh.strip()
    return str(value).strip()
_TEMPLATE_DIRS = frozenset({"contract_example"})
KEY_RULE = "每段以字母开头，仅含字母、数字、下划线；勿用 _ 开头；勿用模板名 contract_example"
VALID_TYPES = frozenset({"time_series", "non_time_series"})
VALID_SCOPES = frozenset({"global", "per_entity"})
_MODULE_REQUIRED = (
    "必须指定 module（启用的 custom 模块名）。"
    "见 docs/backlog/user_extensibility/CUSTOM_MODULE_CONTENT.md"
)


class UserContractOps:
    """contract_example → userspace contract；登记 USER_DATA_KEY；拒写模板目录。"""

    @classmethod
    def scaffold(
        cls,
        *,
        key: str,
        module: str,
        data_key: Optional[str] = None,
        const_name: Optional[str] = None,
        contract_type: str = "non_time_series",
        scope: str = "global",
        list_data_key: str = "",
        display_name: str = "",
    ) -> Dict[str, Any]:
        parsed = cls._normalize_folder_key(key)
        if isinstance(parsed, dict):
            return parsed
        if parsed in _TEMPLATE_DIRS or parsed.split("/")[-1] in _TEMPLATE_DIRS:
            return {"ok": False, "error": f"不能使用模板目录名: {parsed}"}

        ctype = str(contract_type or "non_time_series").strip().lower()
        if ctype not in VALID_TYPES:
            return {
                "ok": False,
                "error": f"contract_type 无效: {ctype}，允许 {sorted(VALID_TYPES)}",
            }
        sc = str(scope or "global").strip().lower()
        if sc not in VALID_SCOPES:
            return {
                "ok": False,
                "error": f"scope 无效: {sc}，允许 {sorted(VALID_SCOPES)}",
            }
        list_key = str(list_data_key or "").strip()
        if sc == "per_entity" and not list_key:
            return {
                "ok": False,
                "error": "scope=per_entity 时必须提供 list_data_key（如 stock.list）",
            }

        dk = str(data_key or "").strip() or cls.default_data_key(parsed)
        if not _DATA_KEY_RE.match(dk):
            return {
                "ok": False,
                "error": (
                    f"data_key 不合法: {dk}。"
                    "须为点分小写段，如 my.custom.data"
                ),
            }
        const = str(const_name or "").strip() or cls.const_name_for(dk)
        if not _CONST_RE.match(const):
            return {
                "ok": False,
                "error": f"const_name 不合法: {const}（须 SCREAMING_SNAKE）",
            }

        try:
            dest, relative = cls._folder_for_write(parsed, module=module)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        if dest.exists():
            return {"ok": False, "error": f"目标已存在: {relative}"}

        template = ProjectContext.path.get_data_contract_scaffold_template()
        if not template.is_dir():
            return {
                "ok": False,
                "error": "契约模板不存在: system/templates/data_contract/contract_example",
            }

        display = str(display_name or "").strip() or parsed.replace("/", ".")
        contract_class_name = cls._contract_class_name(parsed)

        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(template, dest, ignore=_IGNORE)
            cls._rewrite_placeholders(
                dest,
                const_name=const,
                data_key=dk,
                contract_type=ctype,
                scope=sc,
                list_data_key=list_key,
                display_name=display,
                contract_class_name=contract_class_name,
            )
            cls._ensure_data_keys_file(dest.parent)
        except OSError as exc:
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            return {"ok": False, "error": f"无法创建契约目录: {exc}"}
        except ValueError as exc:
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            return {"ok": False, "error": str(exc)}

        return {
            "ok": True,
            "key": parsed,
            "module": str(module).strip(),
            "path": relative,
            "data_key": dk,
            "const_name": const,
            "contract_type": ctype,
            "scope": sc,
            "list_data_key": list_key or None,
            "files": ["declaration.py", "contract.py", "schema.py"],
            "note": (
                f"已生成空契约骨架（{const} = {dk!r}）。"
                "接着 write_user_contract_files，"
                f"再 apply_user_data_key(const_name={const!r}, data_key={dk!r})，"
                "最后 validate_user_contract。"
            ),
        }

    @classmethod
    def write_files(
        cls,
        *,
        key: str,
        declaration_py: str = "",
        contract_py: str = "",
        issued_py: str = "",
        schema_py: str = "",
    ) -> Dict[str, Any]:
        parsed = cls._normalize_folder_key(key)
        if isinstance(parsed, dict):
            return parsed
        dest, relative = cls._folder(parsed)
        if not dest.is_dir():
            return {
                "ok": False,
                "error": f"契约不存在: {relative}。请先 scaffold_user_contract",
            }
        if parsed in _TEMPLATE_DIRS or any(
            seg.startswith("_") for seg in Path(parsed).parts
        ):
            return {"ok": False, "error": f"拒绝写入模板/私有目录: {relative}"}

        decl_body = str(declaration_py or "")
        contract_body = str(contract_py or "")
        issued_body = str(issued_py or "")
        schema_body = str(schema_py or "")
        if (
            not decl_body.strip()
            and not contract_body.strip()
            and not issued_body.strip()
            and not schema_body.strip()
        ):
            return {
                "ok": False,
                "error": "至少提供 declaration_py、contract_py、issued_py、schema_py 之一",
            }

        written: List[str] = []
        try:
            if decl_body.strip():
                syntax = cls._syntax_error(decl_body, "declaration.py")
                if syntax:
                    return {"ok": False, "key": parsed, "error": syntax}
                if "_DECLARATION" not in decl_body:
                    return {
                        "ok": False,
                        "key": parsed,
                        "error": "declaration.py 须导出 *_DECLARATION。文件没有被改。",
                    }
                (dest / "declaration.py").write_text(
                    decl_body if decl_body.endswith("\n") else decl_body + "\n",
                    encoding="utf-8",
                )
                written.append("declaration.py")
            if contract_body.strip():
                syntax = cls._syntax_error(contract_body, "contract.py")
                if syntax:
                    return {"ok": False, "key": parsed, "error": syntax}
                if "BaseContract" not in contract_body:
                    return {
                        "ok": False,
                        "key": parsed,
                        "error": "contract.py 须继承 BaseContract。文件没有被改。",
                    }
                if "class " not in contract_body:
                    return {
                        "ok": False,
                        "key": parsed,
                        "error": "contract.py 缺少类定义。文件没有被改。",
                    }
                (dest / "contract.py").write_text(
                    contract_body if contract_body.endswith("\n") else contract_body + "\n",
                    encoding="utf-8",
                )
                written.append("contract.py")
            if issued_body.strip():
                syntax = cls._syntax_error(issued_body, "issued.py")
                if syntax:
                    return {"ok": False, "key": parsed, "error": syntax}
                (dest / "issued.py").write_text(
                    issued_body
                    if issued_body.endswith("\n")
                    else issued_body + "\n",
                    encoding="utf-8",
                )
                written.append("issued.py")
            if schema_body.strip():
                syntax = cls._syntax_error(schema_body, "schema.py")
                if syntax:
                    return {"ok": False, "key": parsed, "error": syntax}
                if "schema" not in schema_body:
                    return {
                        "ok": False,
                        "key": parsed,
                        "error": "schema.py 须导出 schema 变量。文件没有被改。",
                    }
                (dest / "schema.py").write_text(
                    schema_body if schema_body.endswith("\n") else schema_body + "\n",
                    encoding="utf-8",
                )
                written.append("schema.py")
        except OSError:
            return {"ok": False, "error": f"无法写入 {relative} 下的契约文件"}

        return {
            "ok": True,
            "key": parsed,
            "path": relative,
            "files": written,
            "note": "文件已覆盖。接着 apply_user_data_key（若尚未登记），再 validate_user_contract。",
        }

    @classmethod
    def apply_user_data_key(
        cls,
        *,
        const_name: str,
        data_key: str,
        key: str,
    ) -> Dict[str, Any]:
        const = str(const_name or "").strip()
        dk = str(data_key or "").strip()
        if not const:
            return {"ok": False, "error": "const_name 不能为空"}
        if not _CONST_RE.match(const):
            return {"ok": False, "error": f"const_name 不合法: {const}（须 SCREAMING_SNAKE）"}
        if not dk:
            return {"ok": False, "error": "data_key 不能为空"}
        if not _DATA_KEY_RE.match(dk):
            return {
                "ok": False,
                "error": f"data_key 不合法: {dk}。须为点分小写段，如 my.custom.data",
            }

        folder_key = str(key or "").strip()
        if not folder_key:
            return {
                "ok": False,
                "error": "必须指定 key（契约目录名），以定位模块内 data_keys.py",
            }
        try:
            path = cls._data_keys_path_for_contract(folder_key)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        cls._ensure_data_keys_file(path.parent)
        if not path.is_file():
            return {"ok": False, "error": f"data_keys.py 不存在: {path}"}

        current = cls._load_user_data_key_map(path)
        if current is None:
            return {"ok": False, "error": "无法加载 USER_DATA_KEY"}

        for existing_const, existing_val in current.items():
            if existing_const == const:
                if existing_val == dk:
                    return {
                        "ok": True,
                        "const_name": const,
                        "data_key": dk,
                        "unchanged": True,
                        "note": "USER_DATA_KEY 已含相同条目。",
                    }
                return {
                    "ok": False,
                    "error": (
                        f"常量 {const} 已存在且值为 {existing_val!r}，"
                        f"与请求 {dk!r} 冲突"
                    ),
                }
            if existing_val == dk and existing_const != const:
                return {
                    "ok": False,
                    "error": (
                        f"data_key {dk!r} 已被 {existing_const} 占用"
                    ),
                }

        merged = dict(current)
        merged[const] = dk
        try:
            text = path.read_text(encoding="utf-8")
            new_text = cls._replace_user_data_key_class(text, merged)
            path.write_text(new_text, encoding="utf-8")
        except Exception as exc:
            return {"ok": False, "error": f"无法写入 data_keys.py: {exc}"}

        return {
            "ok": True,
            "const_name": const,
            "data_key": dk,
            "note": "已写入 USER_DATA_KEY。接着 validate_user_contract。",
        }

    @classmethod
    def validate(cls, *, key: str, reload: bool = True) -> Dict[str, Any]:
        parsed = cls._normalize_folder_key(key)
        if isinstance(parsed, dict):
            return parsed
        dest, relative = cls._folder(parsed)
        decl_file = dest / "declaration.py"
        contract_file = dest / "contract.py"
        if not decl_file.is_file() or not contract_file.is_file():
            return {
                "ok": False,
                "key": parsed,
                "errors": [f"契约文件不齐: {relative}。需要 declaration.py 和 contract.py"],
            }

        errors: List[str] = []
        for label, path in (("declaration.py", decl_file), ("contract.py", contract_file)):
            try:
                source = path.read_text(encoding="utf-8")
                ast.parse(source, filename=label)
            except SyntaxError as exc:
                errors.append(f"{label} 语法错误: 第 {exc.lineno or '?'} 行: {exc.msg}")
            except UnicodeError:
                errors.append(f"{label} 不是 UTF-8")
            except OSError:
                errors.append(f"无法读取 {label}")
        if errors:
            return {"ok": False, "key": parsed, "errors": cls._unique(errors)}

        try:
            keys_path = cls._data_keys_path_for_contract(parsed)
        except ValueError as exc:
            return {
                "ok": False,
                "key": parsed,
                "errors": [f"无法定位模块 data_keys.py: {exc}"],
            }
        user_keys = cls._load_user_data_key_map(keys_path) or {}
        registered_values = set(user_keys.values())

        try:
            decl_mod = cls._load_py_module(decl_file, f"user_contract_decl_{parsed.replace('/', '_')}")
        except Exception as exc:
            return {
                "ok": False,
                "key": parsed,
                "errors": [f"导入 declaration.py 失败: {exc}"],
            }

        declarations: List[tuple[str, Dict[str, Any], str]] = []
        for attr_name in dir(decl_mod):
            if not attr_name.endswith("_DECLARATION") or attr_name.startswith("_"):
                continue
            decl = getattr(decl_mod, attr_name)
            if not isinstance(decl, dict):
                errors.append(f"{attr_name} 不是 dict")
                continue
            meta_errors = cls._validate_meta(decl)
            if meta_errors:
                errors.extend(meta_errors)
                continue
            meta = decl.get("meta") or {}
            data_key = str(meta.get("key") or "").strip()
            if not data_key:
                errors.append(f"{attr_name}: 缺少 meta.key")
                continue
            if data_key not in registered_values:
                errors.append(
                    f"data_key {data_key!r} 未在 USER_DATA_KEY 中登记。"
                    "请先 apply_user_data_key"
                )
                continue
            declarations.append((data_key, decl, attr_name))

        if not declarations and not errors:
            errors.append("declaration.py 未找到有效的 *_DECLARATION")

        try:
            contract_mod = cls._load_py_module(
                contract_file, f"user_contract_impl_{parsed.replace('/', '_')}"
            )
        except Exception as exc:
            return {
                "ok": False,
                "key": parsed,
                "errors": cls._unique(errors + [f"导入 contract.py 失败: {exc}"]),
            }

        from core.modules.data_contract.contracts import BaseContract

        contract_classes = [
            attr
            for attr_name in dir(contract_mod)
            for attr in [getattr(contract_mod, attr_name)]
            if isinstance(attr, type)
            and issubclass(attr, BaseContract)
            and attr is not BaseContract
        ]
        if not contract_classes:
            errors.append("contract.py 中没有找到继承 BaseContract 的类")

        if errors:
            return {"ok": False, "key": parsed, "errors": cls._unique(errors)}

        primary_key = declarations[0][0]
        discovered = False
        if reload:
            try:
                from core.modules.data_contract import ContractIssuer

                ContractIssuer.reload()
                issuer = ContractIssuer.discover_merged()
                discovered = primary_key in set(issuer.list_available_keys())
                if not discovered:
                    verr = issuer.get_validation_errors()
                    folder_errs = verr.get(Path(parsed).name) or verr.get(parsed) or []
                    if folder_errs:
                        errors.extend(str(x) for x in folder_errs)
                    else:
                        errors.append(
                            f"reload 后仍未发现 data_key: {primary_key}"
                        )
            except Exception as exc:
                errors.append(f"reload/discover 失败: {exc}")

        if errors:
            return {"ok": False, "key": parsed, "errors": cls._unique(errors)}

        return {
            "ok": True,
            "key": parsed,
            "path": relative,
            "data_key": primary_key,
            "declarations": [name for _, _, name in declarations],
            "contract_class": getattr(contract_classes[0], "__name__", "") or "",
            "reloaded": bool(reload),
            "discovered": discovered if reload else None,
            "note": (
                "校验通过并已 reload。"
                if reload
                else "结构校验通过。需要生效时再 ContractIssuer.reload()。"
            ),
        }

    @classmethod
    def describe(cls, *, data_key: str) -> Dict[str, Any]:
        name = str(data_key or "").strip()
        if not name:
            return {"ok": False, "error": "data_key 不能为空"}
        try:
            from core.modules.data_contract import ContractIssuer

            issuer = ContractIssuer()
            issuer.discover()
            if not issuer.is_available(name):
                return {"ok": False, "error": f"未发现契约: {name}"}
            decl = issuer.get_declaration(name)
        except Exception as exc:
            return {"ok": False, "error": f"无法读取契约: {exc}"}
        meta = decl.get("meta") if isinstance(decl.get("meta"), dict) else {}
        return {
            "ok": True,
            "data_key": name,
            "type": meta.get("type"),
            "scope": meta.get("scope"),
            "display_name": _loc_text(meta.get("display_name")),
            "description": _loc_text(meta.get("description")),
            "list_data_key": str(meta.get("list_data_key") or "").strip(),
            "base_time_field": str(meta.get("base_time_field") or "").strip(),
            "entity_keys": [str(item).strip() for item in (meta.get("entity_keys") or []) if str(item).strip()],
            "unique_keys": [str(item).strip() for item in (meta.get("unique_keys") or []) if str(item).strip()],
            "is_customized": bool(decl.get("_is_customized", False)),
            "note": "只读摘要。userspace 契约改文件后须 validate/reload。",
        }

    @classmethod
    def default_data_key(cls, folder_key: str) -> str:
        leaf = Path(str(folder_key).replace("\\", "/")).name
        parts = [p for p in re.split(r"[^a-zA-Z0-9]+", leaf.lower()) if p]
        if len(parts) >= 2:
            return ".".join(parts)
        if len(parts) == 1:
            return f"user.{parts[0]}"
        return "user.custom.data"

    @classmethod
    def const_name_for(cls, data_key: str) -> str:
        parts = [p for p in str(data_key).split(".") if p]
        return "_".join(p.upper() for p in parts) if parts else "USER_CUSTOM_DATA"

    @classmethod
    def is_valid_folder_key(cls, relative_path: str) -> bool:
        text = str(relative_path or "").strip().strip("/")
        if not text or text.startswith("_"):
            return False
        segments = [seg for seg in text.split("/") if seg]
        if not segments or any(seg.startswith("_") for seg in segments):
            return False
        if any(seg in _TEMPLATE_DIRS for seg in segments):
            return False
        return all(bool(_PATH_SEGMENT_RE.match(seg)) for seg in segments)

    @classmethod
    def _normalize_folder_key(cls, key: str) -> str | Dict[str, Any]:
        text = str(key or "").strip().strip("/")
        if not text:
            return {"ok": False, "error": "key 不能为空"}
        if ".." in text.split("/") or text.startswith("/"):
            return {"ok": False, "error": f"目录名不合法：{text}"}
        if not cls.is_valid_folder_key(text):
            return {"ok": False, "error": f"目录名不合法：{text}。{KEY_RULE}"}
        return text

    @classmethod
    def _folder_for_write(cls, key: str, *, module: str) -> tuple[Path, str]:
        if not str(module or "").strip():
            raise ValueError(_MODULE_REQUIRED)
        try:
            write = ModuleManager.resolve_content_write_root(
                CONTENT_KIND_DATA_CONTRACT, module
            )
        except ValueError as exc:
            code = str(exc)
            messages = {
                "module_required": _MODULE_REQUIRED,
                "module_not_found": f"模块不存在: {module}",
                "module_not_custom_code": f"不是可写的 custom 代码模块: {module}",
                "module_not_active": f"模块未启用或不健康: {module}",
            }
            raise ValueError(messages.get(code, code)) from exc
        dest = (write.path / key).resolve()
        if not dest.is_relative_to(write.path) or dest == write.path:
            raise ValueError(f"路径非法: {key}")
        return dest, relative_userspace_path(dest)

    @classmethod
    def _folder(cls, key: str) -> tuple[Path, str]:
        hit = ModuleManager.resolve_content_dir(
            CONTENT_KIND_DATA_CONTRACT, key, marker_file="declaration.py"
        )
        if hit is None:
            raise ValueError(f"未找到契约目录: {key}")
        return hit.path, relative_userspace_path(hit.path)

    @classmethod
    def _data_keys_path_for_contract(cls, key: str) -> Path:
        dest, _ = cls._folder(key)
        return dest.parent / "data_keys.py"

    @classmethod
    def _ensure_data_keys_file(cls, contract_root: Path) -> Path:
        path = contract_root / "data_keys.py"
        if path.is_file():
            return path
        path.write_text(
            '"""用户 DATA_KEY 登记。"""\n\n'
            "class USER_DATA_KEY:\n"
            "    pass\n",
            encoding="utf-8",
        )
        return path
    @classmethod
    def _rewrite_placeholders(
        cls,
        dest: Path,
        *,
        const_name: str,
        data_key: str,
        contract_type: str,
        scope: str,
        list_data_key: str,
        display_name: str,
        contract_class_name: str,
    ) -> None:
        decl = dest / "declaration.py"
        contract_path = dest / "contract.py"
        if not decl.is_file() or not contract_path.is_file():
            raise ValueError(f"模板复制后文件不齐: {dest}")

        # 骨架用字符串 meta.key，避免尚未 apply_user_data_key 时导入失败；
        # 登记后可再 write 成 USER_DATA_KEY.CONST。
        list_line = (
            f'\n        "list_data_key": {list_data_key!r},'
            if scope == "per_entity" and list_data_key
            else ""
        )
        # PER_ENTITY：分区内主键默认 date；GLOBAL：默认 id（用户可再改）
        default_uk = '["date"]' if scope == "per_entity" else '["id"]'
        time_line = (
            '\n        "base_time_field": "date",'
            if contract_type == "time_series"
            else ""
        )
        entity_line = (
            '\n        "entity_keys": ["entity_id"],'
            if scope == "per_entity"
            else ""
        )
        decl.write_text(
            (
                f'"""Userspace data contract: {display_name}.\n\n'
                f"登记：apply_user_data_key(const_name={const_name!r}, data_key={data_key!r})\n"
                f"写回：实现 contract.save / save_batch；静态配置放 meta.saver。\n"
                f'"""\n\n'
                f"{const_name}_DECLARATION = {{\n"
                f'    "meta": {{\n'
                f'        "key": {data_key!r},\n'
                f'        "type": {contract_type!r},\n'
                f'        "scope": {scope!r},{list_line}{time_line}{entity_line}\n'
                f'        "display_name": {display_name!r},\n'
                f'        "description": {display_name!r},\n'
                f'        "unique_keys": {default_uk},\n'
                f'        "contract": None,\n'
                f'        "saver": {{"kind": "csv", "path": ""}},\n'
                f"    }},\n"
                f'    "specific": {{}},\n'
                f"}}\n\n"
                f"__all__ = ['{const_name}_DECLARATION']\n"
            ),
            encoding="utf-8",
        )

        contract_text = contract_path.read_text(encoding="utf-8")
        if "MyCustomContract" not in contract_text:
            raise ValueError("模板 contract.py 缺少 MyCustomContract 占位")
        contract_path.write_text(
            contract_text.replace("MyCustomContract", contract_class_name),
            encoding="utf-8",
        )
        _ = data_key

    @staticmethod
    def _contract_class_name(folder_key: str) -> str:
        leaf = Path(str(folder_key).replace("\\", "/")).name
        parts = [p for p in re.split(r"[^a-zA-Z0-9]+", leaf) if p]
        if not parts:
            return "CustomContract"
        return "".join(p[:1].upper() + p[1:] for p in parts) + "Contract"

    @classmethod
    def _validate_meta(cls, declaration: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        meta = declaration.get("meta")
        if not meta:
            return ["缺少 meta 字段"]
        if not isinstance(meta, dict):
            return ["meta 必须是 dict"]
        for field in ("key", "type", "scope"):
            if field not in meta:
                errors.append(f"meta 缺少必要字段: {field}")
        if "type" in meta and meta["type"] not in VALID_TYPES:
            errors.append(
                f"meta.type 值无效: {meta['type']}，必须是 {sorted(VALID_TYPES)}"
            )
        if "scope" in meta and meta["scope"] not in VALID_SCOPES:
            errors.append(
                f"meta.scope 值无效: {meta['scope']}，必须是 {sorted(VALID_SCOPES)}"
            )
        if meta.get("scope") == "per_entity":
            if not str(meta.get("list_data_key") or "").strip():
                errors.append(
                    "meta.scope=per_entity 时必须提供 meta.list_data_key"
                )
            ek = meta.get("entity_keys") or []
            if not isinstance(ek, list) or not [x for x in ek if str(x).strip()]:
                errors.append(
                    "meta.scope=per_entity 时必须提供非空 meta.entity_keys"
                )
        uk = meta.get("unique_keys")
        if not isinstance(uk, list) or not [x for x in uk if str(x).strip()]:
            errors.append("meta.unique_keys 必须为非空 list（流通契约行级主键）")
        if meta.get("type") == "time_series":
            if not str(meta.get("base_time_field") or "").strip():
                errors.append(
                    "meta.type=time_series 时必须提供 meta.base_time_field"
                )
        if isinstance(uk, list) and isinstance(meta.get("entity_keys"), list):
            overlap = sorted(
                {str(x).strip() for x in uk if str(x).strip()}
                & {
                    str(x).strip()
                    for x in (meta.get("entity_keys") or [])
                    if str(x).strip()
                }
            )
            if overlap:
                errors.append(
                    f"meta.unique_keys 与 meta.entity_keys 不得重叠: {overlap}"
                )
        schema = meta.get("schema")
        if schema is not None:
            if not isinstance(schema, dict):
                errors.append("meta.schema 必须是 dict")
            elif not isinstance(schema.get("fields"), list):
                errors.append("meta.schema.fields 必须是 list（可与 tables field 同构）")
        saver = meta.get("saver")
        if saver is not None and not isinstance(saver, dict):
            errors.append("meta.saver 必须是 dict 或省略")
        return errors

    @classmethod
    def _load_user_data_key_map(cls, path: Path) -> Optional[Dict[str, str]]:
        if not path.is_file():
            return None
        try:
            module = cls._load_py_module(path, "user_data_keys_ops")
            klass = getattr(module, "USER_DATA_KEY", None)
            if klass is None:
                return None
            out: Dict[str, str] = {}
            for name in dir(klass):
                if name.startswith("_"):
                    continue
                value = getattr(klass, name)
                if isinstance(value, str):
                    out[name] = value
            return out
        except Exception:
            return None

    @classmethod
    def _replace_user_data_key_class(
        cls, text: str, mapping: Dict[str, str]
    ) -> str:
        idx = text.find("class USER_DATA_KEY")
        if idx < 0:
            raise ValueError("data_keys.py 缺少 class USER_DATA_KEY")
        # Keep prefix (docstring / imports); rewrite from class to EOF or next top-level.
        lines = [
            "class USER_DATA_KEY:",
            '    """用户自定义数据键值（枚举常量）。"""',
            "",
        ]
        for const, value in mapping.items():
            lines.append(f"    {const} = {value!r}")
        lines.append("")
        lines.append("__all__ = ['USER_DATA_KEY']")
        lines.append("")
        # Preserve module docstring / leading comments before class
        prefix = text[:idx].rstrip() + "\n\n"
        return prefix + "\n".join(lines)

    @staticmethod
    def _load_py_module(path: Path, module_name: str) -> Any:
        # Drop stale module so edits are visible in-process.
        sys.modules.pop(module_name, None)
        spec = importlib.util.spec_from_file_location(module_name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"无法加载: {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module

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
