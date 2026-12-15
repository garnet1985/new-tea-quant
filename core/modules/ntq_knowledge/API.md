# API — ntq_knowledge

**模块：** `modules.ntq_knowledge` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

## Facade

`from core.modules.ntq_knowledge import NtqKnowledge`

| 方法 | 说明 |
|------|------|
| `wiki_root()` | 语料根 `Path` |
| `search_wiki(query, *, limit=None)` | 本地 wiki 块检索 |
| `lookup_index(query, *, limit=None, remote_entries=None)` | framework_index；可注入远端 entries |
| `search(query, *, scope="wiki"\|"index"\|"all", …)` | 统一入口 |

返回均为 `dict`（`ok` / `hits` / `count` / …），形状见 `contracts.py`。
