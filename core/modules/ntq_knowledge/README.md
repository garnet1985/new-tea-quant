# modules.ntq_knowledge

产品说明在 `wiki/` 正文里。检索和这些文章在同一个模块，不依赖助手。

```python
from core.modules.ntq_knowledge import NtqKnowledge

NtqKnowledge.search_wiki("怎么读回测报告")
NtqKnowledge.lookup_index("夏普怎么算")
NtqKnowledge.search("止损", scope="all")
```

助手若要重排，或改用远端索引，在调用方做。

## 相关文档

- [架构](./docs/ARCHITECTURE.md)
- [设计](./docs/DESIGN.md)
- [公开 API](./API.md)
- [快速开始](./QUICKSTART.md)
