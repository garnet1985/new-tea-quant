"""链路调试对话用例（按阶段分子目录：nav / work / …）。

用例只描述「用户话 → 意图 → 期望 action」；跑法在 ``evaluate/*_probe``。
"""

from core.modules.agent_legacy.evaluate.dialogues.nav import CASES as NAV_CASES

__all__ = ["NAV_CASES"]
