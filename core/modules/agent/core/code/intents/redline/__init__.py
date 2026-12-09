"""intent=redline：chains + state + classify；选路由在 ``nav/redline``。

- A：有意识要推荐 → guide_a；同一 session 第 2+ 次 A → hard_refuse
- B：无意识/其他帮助 → guide_b，并清 a_count
- insist：直接 hard_refuse
"""

from core.modules.agent.core.code.intents.redline.run import run

__all__ = ["run"]
