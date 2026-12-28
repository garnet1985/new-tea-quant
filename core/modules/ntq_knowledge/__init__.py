"""NTQ 产品知识库（``modules.ntq_knowledge``）。

公开门面::

    from core.modules.ntq_knowledge import NtqKnowledge

    NtqKnowledge.search_wiki("夏普怎么算")
    NtqKnowledge.lookup_index("夏普")
    NtqKnowledge.search("止盈止损", scope="all")
"""

from core.modules.ntq_knowledge.ntq_knowledge import NtqKnowledge

__all__ = ["NtqKnowledge"]
