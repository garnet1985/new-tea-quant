# modules.ntq_knowledge

产品说明书（wiki 薄入口 + 跨模块叙事 + framework_index），**语料与检索同模块**。  
单模块怎么用 → 各业务模块 `USER_GUIDE.md`（助手用 `read_file root=module_doc`）；本模块 wiki 不双写模块契约。

```python
from core.modules.ntq_knowledge import NtqKnowledge

NtqKnowledge.search_wiki("怎么读回测报告")
NtqKnowledge.lookup_index("夏普怎么算")
NtqKnowledge.search("止损", scope="all")
```

LLM 重排、官网远端索引由 **agent** 可选叠加，本模块不依赖 agent。
