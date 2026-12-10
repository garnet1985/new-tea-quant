# content

模型可读文案与 wiki。

| 目录 | 用途 |
|------|------|
| `global/` | 品牌、硬准则 |
| `execution/` | 各 intent / chain 执行文案与 pack（原 `specific/`） |
| `templates/` | present 模版 |

产品 wiki / know_how → **`modules.ntq_knowledge`**（语料与检索同模块）。

代码一级：`infra/` · `policy/` · `nav/` · `tools/` · `intents/`。  
选路在 `nav/`，执行包在 `intents/`，出站呈现在 `infra/present/`；文案跟 `content/execution/` 走。
