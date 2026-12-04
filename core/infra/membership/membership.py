"""官网通用凭证。文件在 userspace，设置页写入，以后的会员功能读取。"""

from __future__ import annotations

from pathlib import Path

from core.infra.membership.constants import RELATIVE_PATH, TOKEN_PATTERN
from core.infra.project_context import ProjectContext

_INVALID_TOKEN_KEY = "infra.membership.err.invalid_token"
_INVALID_TOKEN_ZH = "凭证格式不对。请粘贴官网会员中心显示的通用凭证。"


def _invalid_token_message() -> str:
    """当前语言错误文案；缺 key 时中文兜底。"""
    try:
        from core.infra.locale import Locale

        text = Locale.t(_INVALID_TOKEN_KEY)
        if text and text != _INVALID_TOKEN_KEY:
            return text
    except Exception:
        pass
    return _INVALID_TOKEN_ZH


class Membership:
    """装载状态与读写。HTTP 层只暴露 status / save / clear，不回传明文。"""

    @staticmethod
    def token_file() -> Path:
        return ProjectContext.path.get_membership_token_file()

    @staticmethod
    def read() -> str | None:
        """有效凭证。文件不存在或内容不是通用凭证时返回 None。"""
        path = Membership.token_file()
        if not path.is_file():
            return None
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError:
            return None
        for line in raw.splitlines():
            token = line.strip()
            if not token or token.startswith("#"):
                continue
            return token if TOKEN_PATTERN.fullmatch(token) else None
        return None

    @staticmethod
    def status() -> dict:
        path = Membership.token_file()
        exists = path.is_file()
        configured = Membership.read() is not None
        return {
            "configured": configured,
            "invalid": exists and not configured,
            "path": RELATIVE_PATH,
        }

    @staticmethod
    def save(token: str) -> str | None:
        """写入凭证。格式不对时返回错误文案，成功返回 None。"""
        value = str(token or "").strip()
        if not TOKEN_PATTERN.fullmatch(value):
            return _invalid_token_message()
        path = Membership.token_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value + "\n", encoding="utf-8")
        try:
            path.chmod(0o600)
        except OSError:
            pass
        return None

    @staticmethod
    def clear() -> None:
        path = Membership.token_file()
        if path.is_file():
            path.unlink()
