# ntq_knowledge — 架构

**模块：** `modules.ntq_knowledge` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

用户怎么用，写在本模块 `wiki/` 正文里。检索和这些文章在同一个模块，不依赖助手。

## 主路径

问一句时，可以查文章，也可以查框架索引。索引只指路；文章本身就是答案。助手如果要重排或改用远端索引，在它自己那边做，不写进这里。

```mermaid
sequenceDiagram
  participant Caller as 调用方
  participant Know as NtqKnowledge
  participant Wiki as wiki 正文
  participant Index as framework_index
  alt 查文章
    Caller->>Know: search_wiki
    Know->>Wiki: 对标题、别名、摘要打分
    Wiki-->>Caller: 命中的页
  else 查索引
    Caller->>Know: lookup_index
    Know->>Index: 对关键词打分
    Index-->>Caller: 该去哪一页或哪段代码
  end
```

选卡时先要目录，再按相对路径读某一页。路径不能跳出 wiki 目录。

## 边界

- 负责：wiki 正文、框架索引、本地检索
- 不负责：助手的重排、官网远端索引的运营

## 相关文档

- [设计](./DESIGN.md)
- [README](../README.md)
- [API](../API.md)
