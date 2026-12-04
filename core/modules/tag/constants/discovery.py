"""Discovery 文件名常量。"""

from __future__ import annotations

from core.modules.tag.const import FileName

TAG_FILE_NAME = FileName.TAG.value
TAG_SETTINGS_FILE_NAME = FileName.SETTINGS.value

__all__ = ["TAG_FILE_NAME", "TAG_SETTINGS_FILE_NAME"]