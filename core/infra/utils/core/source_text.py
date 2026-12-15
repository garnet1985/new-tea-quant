"""用户扩展源码的文本工具：语法、目录名、JSON 字面量、settings 里的 meta.key。

没有策略 / 标签 / 契约领域。各模块的脚手架仍在自己的 ops 里。
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Sequence


_SEGMENT = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*$")


class SourceText:
    """无业务的源码文本。公开入口是 ``Utils.source``。"""

    @staticmethod
    def syntax_error(body: str, label: str) -> str:
        """源码字符串的语法错误说明。没有错误则空串。"""
        try:
            ast.parse(body, filename=label)
        except SyntaxError as exc:
            return f"{label} 语法错误: 第 {exc.lineno or '?'} 行: {exc.msg}"
        return ""

    @staticmethod
    def syntax_error_file(path: Path, label: str) -> str:
        """读文件再查语法。读不了或不是 UTF-8 时返回说明。"""
        try:
            source = path.read_text(encoding="utf-8")
            ast.parse(source, filename=label)
        except SyntaxError as exc:
            return f"{label} 语法错误: 第 {exc.lineno or '?'} 行: {exc.msg}"
        except UnicodeError:
            return f"{label} 不是 UTF-8"
        except OSError:
            return f"无法读取 {label}"
        return ""

    @staticmethod
    def unique(items: Sequence[str]) -> list[str]:
        """去重并丢掉空串，保持原顺序。"""
        seen: set[str] = set()
        out: list[str] = []
        for item in items:
            if item and item not in seen:
                seen.add(item)
                out.append(item)
        return out

    @staticmethod
    def valid_folder_key(
        relative_path: str,
        *,
        forbidden: Sequence[str] = (),
        single_segment: bool = False,
    ) -> bool:
        """路径每段以字母开头，只含字母、数字、下划线，且不以 ``_`` 开头。"""
        text = str(relative_path or "").strip().strip("/")
        if not text or text.startswith("_"):
            return False
        if single_segment and ("/" in text or "\\" in text):
            return False
        segments = [seg for seg in text.split("/") if seg]
        if not segments or any(seg.startswith("_") for seg in segments):
            return False
        blocked = set(forbidden)
        if any(seg in blocked for seg in segments):
            return False
        return all(bool(_SEGMENT.match(seg)) for seg in segments)

    @staticmethod
    def coerce_json_literals(body: str) -> str:
        """把 JSON 的 true / false / null 换成 Python 字面量，便于 ``literal_eval``。"""
        return (
            str(body or "")
            .replace(": true", ": True")
            .replace(": false", ": False")
            .replace(": null", ": None")
        )

    @staticmethod
    def python_literal(value: Any) -> str:
        """把嵌套 dict / list 写成 Python 源码。布尔先于整数判断。"""
        if isinstance(value, bool):
            return "True" if value else "False"
        if value is None:
            return "None"
        if isinstance(value, str):
            return repr(value)
        if isinstance(value, (int, float)):
            return repr(value)
        if isinstance(value, list):
            if not value:
                return "[]"
            inner = ", ".join(SourceText.python_literal(item) for item in value)
            return "[" + inner + "]"
        if isinstance(value, dict):
            if not value:
                return "{}"
            parts = [
                repr(str(key)) + ": " + SourceText.python_literal(item)
                for key, item in value.items()
            ]
            return "{" + ", ".join(parts) + "}"
        return repr(value)

    @staticmethod
    def dict_after(body: str, marker: str) -> Optional[Dict[str, Any]]:
        """取 ``marker`` 之后第一个 ``{...}`` 的字典。解析失败返回 None。"""
        text = str(body or "")
        at = text.find(marker)
        if at < 0:
            return None
        start = text.find("{", at)
        if start < 0:
            return None
        try:
            value = ast.literal_eval(text[start:])
        except (SyntaxError, ValueError):
            return None
        return value if isinstance(value, dict) else None

    @staticmethod
    def scrub_path(text: str, folder: Path, relative: str) -> str:
        """把报错里的绝对目录换成相对路径。"""
        return (
            str(text)
            .replace(str(folder.resolve()), relative)
            .replace(str(folder), relative)
        )

    @staticmethod
    def write_settings_meta_key(settings_file: Path, key: str) -> None:
        """把 ``settings.py`` 里 ``meta.key`` 写成 ``key``。写不进去则抛 ``ValueError``。"""
        if not settings_file.is_file():
            raise ValueError(f"缺少 settings.py: {settings_file}")
        text = settings_file.read_text(encoding="utf-8")
        escaped = str(key or "").strip().replace("\\", "\\\\").replace('"', '\\"')
        if not escaped:
            raise ValueError("meta.key 不能为空")
        if re.search(r'["\']key["\']\s*:', text):
            new_text, count = re.subn(
                r'("key"\s*:\s*")[^"]*(")',
                rf"\g<1>{escaped}\g<2>",
                text,
                count=1,
            )
            if count != 1:
                raise ValueError(f"无法写入 meta.key：{key}")
            settings_file.write_text(new_text, encoding="utf-8")
            return
        patterns = (
            (r'("meta"\s*:\s*\{)(\s*\n)', rf'\1\n        "key": "{escaped}",\2'),
            (r'("meta"\s*:\s*\{)(\s*\})', rf'\1\n        "key": "{escaped}",\n    \2'),
        )
        for pattern, repl in patterns:
            new_text, count = re.subn(pattern, repl, text, count=1)
            if count == 1:
                settings_file.write_text(new_text, encoding="utf-8")
                return
        raise ValueError(f"无法在 {settings_file} 中注入 meta.key")

    @staticmethod
    def resolve_child(
        raw_path: str,
        root: Path,
        *,
        valid: Callable[[str], bool],
    ) -> tuple[Path, str]:
        """把用户给的路径收成 ``root`` 下的目录和相对 key。"""
        text = str(raw_path or "").strip()
        if not text:
            raise ValueError("目标路径不能为空")
        base = root.resolve()
        candidate = Path(text).expanduser()
        if candidate.is_absolute():
            dest = candidate.resolve()
            try:
                key = dest.relative_to(base).as_posix()
            except ValueError as exc:
                raise ValueError(f"目标路径须在 {base} 下") from exc
        else:
            key = text.strip("/")
            dest = (base / key).resolve()
        if not key or key.startswith("..") or not dest.is_relative_to(base):
            raise ValueError("目标路径无效")
        if not valid(key):
            raise ValueError(
                "路径须为 machine-readable：每段以字母开头，仅含字母、数字、下划线"
                f"（当前: {key!r}）"
            )
        return dest, key
