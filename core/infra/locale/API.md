# Locale API

**模块：** `infra.locale` · **版本：** `0.6.0`

**最低支持核心版本：** `0.6.0`

## 入口

`from core.infra.locale import Locale`

| 方法 | 说明 |
|------|------|
| `t(key, *, lang=None)` | 当前语言 → 缺则 `en` → 仍缺返回 key；v1 无格式化 |
| `get_lang()` | 当前语言（prefs，缺省用 `conf/defaults.yaml` 的 `default_lang`） |
| `set_lang(lang)` | 写入 `userspace/system/prefs/locale.json` |
| `available_langs()` | 已启用模块磁盘上出现过的语言目录 |
| `ui_lang_codes()` | 产品切换器语言码（`PRIMARY_LANGS`：当前 `en` / `zh-Hans`） |
| `status()` | `{ lang, available[{code,label,short,flag}] }`；`flag` 为 ISO 国家码（`cn`/`gb`…） |
| `reload()` | 清空文案缓存 |

## BFF

- `GET /api/v1/locale` → `status()`
- `PUT /api/v1/locale` body `{ "lang": "zh-Hans" }`

## 目录约定

每模块 `locale/<lang>/*.json` 扁平对象；必有 `en/`。产品官方包维护 `en` + `zh-Hans`。中文禁止地区码目录（须用 `zh-Hans`；`zh-Hant` 命名仍合法，但不进产品切换器、core 不维护官方繁体包）。
