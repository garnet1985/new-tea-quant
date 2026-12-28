# Locale API

**模块：** `infra.locale` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

## 入口

`from core.infra.locale import Locale, loc`

| 符号 | 说明 |
|------|------|
| `Locale.t(key, *, lang=None)` | 只查当前语言包；缺词条返回 `⟪key⟫`（不静默串中/英）；v1 无格式化 |
| `Locale.get_lang()` | 当前语言：已 `set_lang` 用 prefs；否则中文系统→`zh_hans`，否则 conf/`zh_hans` |
| `Locale.set_lang(lang)` | 用户显式选择，写入 `userspace/system/config/prefs/locale.json`（之后覆盖默认） |
| `Locale.detect_system_lang()` | 探测宿主语言并映射到产品码；失败 `None` |
| `Locale.available_langs()` | 已启用模块磁盘上出现过的语言目录 |
| `Locale.ui_lang_codes()` | 产品切换器语言码（`PRIMARY_LANGS`：`zh_hans` 在前，`en` 在后） |
| `Locale.status()` | `{ lang, available[{code,label,short,flag}] }`；`flag` 为 ISO 国家码（`cn`/`gb`…） |
| `Locale.reload()` | 清空文案缓存 |
| `loc(zh_hans=…, en=…, default=…)` | userspace 配置内联多语（策略/标签/data_contract 等共用）；**不是** `t(key)` |
| `resolve_localized(value)` | 递归把 `loc(...)` 标记收成当前语言字符串 |

## BFF

- `GET /api/v1/locale` → `status()`
- `PUT /api/v1/locale` body `{ "lang": "zh_hans" }`

## 目录约定

每模块 `locale/<lang>/*.json` 扁平对象；必有 `en/`。产品官方包维护 `en` + `zh_hans`。中文禁止地区码目录（须用 `zh_hans`；`zh_hant` 命名仍合法，但不进产品切换器、core 不维护官方繁体包）。

合并顺序：`ModuleManager.list_active()`（依赖在前）；同 key 后写覆盖并告警。
