# BFF ↔ FED 模块协议（草案 v0.1）

**状态：** 草案，供拍板；未定稿前不实施主线代码。  
**边界：** [BOUNDARY.md](./BOUNDARY.md)  
**总设计：** [DESIGN.md](./DESIGN.md)  
**依赖前提：** Module Manager 清单 + Locale `t()`（BFF 侧先译）；conf override 可后于本协议最小子集。

---

## 1. 目标与非目标

### 目标

1. FED **只渲染官方组件**；扩展贡献 **DTO**，不上传/执行扩展前端代码。
2. 固定少量 HTTP 路由，覆盖：清单、开关（仅 custom）、槽位、动作、conf 读写。
3. 文案：响应里已是 **译后字符串**（BFF `t()`）；FED 首期无第二套 i18n。
4. 坏包 / 禁用模块：不出现在可操作面；不拖垮设置页。

### 非目标（v1）

- 任意页面树 / 任意路由 / 任意 template。
- Hook 通过 HTTP 注册或远程装模块。
- FED 拉 raw locale key 再本地翻（可后期加 catalog，不挡 v1）。
- 用本协议重写现有业务域 API（strategy/tag/… 保持现状；本协议只管「模块壳 + 槽位」）。

---

## 2. 原则

| # | 原则 |
|---|------|
| P1 | **槽位封闭**：只认 core 预声明的 `slot_id`；未知 slot → 404/空列表，不动态发明。 |
| P2 | **`type` 封闭**：UI 节点的 `type` 必须在 FED 渲染白名单内；未知 → BFF 过滤并记日志，FED 永不收到。 |
| P3 | **写操作收敛**：状态变更只走 `enabled` / `conf` / `actions`；无「执行任意 Python」。 |
| P4 | **身份来自 Manager**：`module` = `module_info.name`；不以目录猜测。 |
| P5 | **package 决定开关权**：仅 `custom` 可改 `enabled`；`core` 只读。 |
| P6 | **api_version**：响应带协议版本；破坏性变更升版，FED 可拒不识别版本。 |
| P7 | **展示合一**：怎么画 + 画什么 **合成一个 UI 节点**（`type` + 同级展示字段）；接线信息放 `meta` / 条目顶栏，不拆第二套 content 对象。 |

---

## 3. 路由总表

前缀（与现有一致）：`/api` + 资源路径。草案资源根：

```text
/api/v1/modules/...
```
（与现有 FED `API_VERSION_PREFIX` 一致；实现勿再用无版本前缀的 `/api/modules`。）

| Method | Path | 作用 | 谁可写 |
|--------|------|------|--------|
| GET | `/api/v1/modules/catalog` | 全量/过滤后的模块清单（只读视图） | — |
| GET | `/api/v1/modules/{name}` | 单模块摘要 | — |
| PUT | `/api/v1/modules/{name}/enabled` | 开/关 | **仅 custom**；否则 403 |
| GET | `/api/v1/modules/slots/{slot_id}` | 某槽位贡献 DTO（`settings_content` 必带 `?section=`） | — |
| POST | `/api/v1/modules/actions` | 执行已声明 action | 见 action 策略 |
| GET | `/api/v1/modules/{name}/conf` | 合并后 conf（defaults ⊕ userspace） | — |
| PUT | `/api/v1/modules/{name}/conf` | 写 userspace override（允许的键） | 见 conf 策略 |
| GET | `/api/v1/locale` | 当前语言 + 可选项 | — |
| PUT | `/api/v1/locale` | 写 userspace 语言偏好 | 全用户 |
| GET | `/api/v1/locale/messages?prefix=` | 已译扁平文案包（FED 壳；BFF 先 `t()`） | — |

**说明**

- 不另开 `/api/extensions`：与「模块」词汇统一。
- 现有 `/api/settings/*` 等业务接口保留；设置页 **模块区** 逐步改吃本协议，不一次性搬家。
- `locale/messages`：`prefix` 可选（如 `ui.settings.nav.`）；响应 `messages` 已是当前语言字符串，FED 不做第二套 i18n。

---

## 4. 公共响应壳

```json
{
  "api_version": 1,
  "ok": true,
  "data": { },
  "error": null
}
```

失败时：

```json
{
  "api_version": 1,
  "ok": false,
  "data": null,
  "error": {
    "code": "module_not_custom",
    "message": "已译人话"
  }
}
```

`message` 已经过 `t()`。`code` 稳定机器码（英文 snake），供 FED 分支，不直接展示。

---

## 5. Catalog DTO

`GET /api/modules/catalog?package=&group=&q=`

```json
{
  "api_version": 1,
  "modules": [
    {
      "name": "modules.ntq_external",
      "package": "custom",
      "group": "official",
      "version": "0.6.1",
      "min_compatible_core": "0.6.0",
      "display_title": "…",
      "description": "…",
      "enabled": true,
      "can_disable": true,
      "health": "ok",
      "health_detail": null,
      "hooks_declared": false,
      "has_conf": true
    }
  ]
}
```

| 字段 | 含义 |
|------|------|
| `enabled` | Manager 视角；`package: core` 恒 true |
| `can_disable` | `package == custom` |
| `health` | `ok` \| `degraded` \| `error` \| `missing` |
| `display_title` / `description` | BFF 出站：`Locale.t("{name}.module_title")` / `"{name}.module_description"`；缺词条回落 `module_info` 原文 |
| `settings_href` | 可选；已暴露到设置 UI 时的入口（`/settings/…` 或带 `#锚点`）；FED 齿轮仅在有此字段时显示 |
| `group` | UI 自由标签 → FED section |

`PUT .../enabled` body：`{ "enabled": true }`  
非 custom → `403` + `module_not_custom`。依赖不满足 → `409` + `dependency_unmet`（细节随 Manager）。

---

## 6. 槽位与 UI 节点

### 6.1 两条信息，不是三条

| 块 | 含义 | 形态 |
|----|------|------|
| **`ui`** | **怎么展示 + 展示什么**（已合并） | 一个节点：`type` 选官方渲染器，其余字段即该渲染器的展示/控件参数（含已译文案、当前值） |
| **`meta`（+ 条目顶栏）** | **其它接线** | `id` / `module` / `order`、action、conf 绑定、权限相关等——不参与「长什么样」 |

不拆 `renderer` 与 `content` 两套对象：业界 SDUI / Drupal `#type` / Lovelace `type` 也是 **类型与料在同一字典里**。

### 6.2 设置页槽位（v1 必开）

设置页已是 **左 SideNav + 右内容**（见 `settingsPage`）。协议对齐这一布局，至少两个槽：

| `slot_id` | 放置 | 贡献什么 |
|-----------|------|----------|
| `settings_nav` | **左侧导航** | 导航项（进入右侧某一 `section`） |
| `settings_content` | **右侧内容** | 该 `section` 下的 UI 树（文字 / section / inputs / …） |

```text
┌─────────────┬──────────────────────────────┐
│ settings_nav│  settings_content?section=…  │
│  · 会员     │  section / text / message    │
│  · …        │  number / switch / …         │
│  · (模块项) │  （按模块慢慢补 type）         │
└─────────────┴──────────────────────────────┘
```

**关系**

- 导航项的 `section`（稳定 id，如 `membership` / `my_screener`）= 内容槽查询参数。
- 官方已有面板（membership / system / …）首期可仍走现有 React 路由；**模块贡献**经两槽挂上。日后官方面板也可迁成同一协议，不强迫一次搬家。
- 内容里的具体 `type`（文案、section、inputs）**不预扫全库**：哪个 core/custom 模块要用再补契约与渲染器（§6.5）。

**`GET /api/modules/slots/settings_nav`**

```json
{
  "api_version": 1,
  "slot_id": "settings_nav",
  "items": [
    {
      "id": "nav.my_screener",
      "module": "my_screener",
      "order": 900,
      "ui": {
        "type": "nav_item",
        "label": "筛选器",
        "section": "my_screener",
        "icon": "dataObject"
      },
      "meta": {}
    }
  ]
}
```

- `section`：路径段，FED 合成 `/settings/{section}`（与现网 `SETTINGS_TABS.path` 同形）。
- `icon`：仅 `iconRegistry` 白名单名；可省略。
- 与官方 tab **同 `section` 撞车** → BFF 拒收或告警（实现时定）；模块应用自己的 section id。

**`GET /api/modules/slots/settings_content?section=my_screener`**

```json
{
  "api_version": 1,
  "slot_id": "settings_content",
  "section": "my_screener",
  "items": [
    {
      "id": "my_screener.intro",
      "module": "my_screener",
      "order": 10,
      "ui": {
        "type": "message",
        "body": "已译说明",
        "status": "info"
      },
      "meta": {}
    },
    {
      "id": "my_screener.form",
      "module": "my_screener",
      "order": 20,
      "ui": {
        "type": "section",
        "title": "参数",
        "children": [
          {
            "type": "number",
            "key": "max_results",
            "label": "最大结果数",
            "value": 50,
            "integer": true
          },
          {
            "type": "switch",
            "key": "enabled_filter",
            "label": "启用过滤",
            "value": true
          }
        ]
      },
      "meta": { "conf_bind": true }
    },
    {
      "id": "my_screener.reindex",
      "module": "my_screener",
      "order": 30,
      "ui": {
        "type": "button",
        "label": "重建索引",
        "confirm": "确认重建？"
      },
      "meta": { "action_id": "my_screener.reindex" }
    }
  ]
}
```

- 缺 `section` → 400。
- 无贡献 → `items: []`（右侧可空或显示占位；官方路由面板不受影响）。

### 6.3 贡献条目通则

规则：

- 只聚合 **enabled 且 health 可展示** 的模块贡献。
- `order` 小在前；同 order 按 `module` 名稳定排序。
- `id` 全局唯一（建议 `module` + 局部后缀）。
- **`ui` 可嵌套**：容器型 `type`（如 `section`）用 `children[]`，子节点同样是「`type` + 展示字段」合一。
- **贡献来源（已落地）：** 启用且健康的模块根下 **`ui/settings_slots.yaml`**（声明式 DTO）→ BFF 聚合；不是 FED 扫目录。可选再挂显式 Python 贡献者（动态值）。模板见 [`docs/doc_templates/module/ui/settings_slots.yaml`](../../doc_templates/module/ui/settings_slots.yaml)。
- 与官方设置 tab **同 `section`** 的 nav 项 → BFF **跳过**（FED 也会滤官方 path）。
- 交互接线（`action_id`、`conf_bind`）进 **`meta`**；v1：**动作 id 放 `meta.action_id`**。`conf_bind: true` 时 BFF 用合并 conf 填 input 的 `value`（模块须已登记 conf 暴露键）。

### 6.4 `type` 白名单（v1，对齐现有组件库）

`type` = FED 注册表键，**不是** React 文件路径。BFF/模块只许输出下表（可再缩，勿先做大）。

**导航（仅 `settings_nav`）：**

| `type` | 对齐 | 同级常用字段 |
|--------|------|----------------|
| `nav_item` | 合成 SideNav item | `label`, `section`, `icon?` |

**块级（`settings_content` 等；对 `ui/layout`、`ui/message`、`ui/button`）：**

| `type` | 对齐组件（示意） | 同级常用字段（均已译/已决议） |
|--------|------------------|--------------------------------|
| `section` | `ui/layout/section` + Heading | `title?`, `children[]` |
| `message` | `ui/message/message` | `title?`, `body`, `status?` |
| `text` | `ui/text/text` / TextBlock | `body`（纯展示，无 key） |
| `button` | `ui/button/button` | `label`, `confirm?`, `disabled?` |

**字段级（对 editor / `ui/input`；随模块需要再补）：**

| `type` | 对齐 | 同级常用字段 |
|--------|------|----------------|
| `text_input` | TextField | `key`, `label`, `value`, `help?` |
| `number` | NumberField | `key`, `label`, `value`, `min?`, `max?`, `step?`, `integer?` |
| `switch` | Switch | `key`, `label`, `value` |
| `select` | Select | `key`, `label`, `value`, `options: [{value, label}]` |

v1 **不做**：富文本、上传、任意嵌套 object 编辑、自定义 React、直接点名 `ntq-ui/*` 业务件。

- 未知 `type` → BFF 丢弃该节点（含子树）。
- 白名单扩容 = 协议小步变更（记入 changelog；必要时升 `api_version`）。

### 6.5 扩容策略（已拍板）

**不**预先给全库 `ui/*` 写契约。设置页 **导航 + 内容** 两槽先开；内容内部 `type` 按模块补。

1. 底座：缺控补控（如 NumberField）→ 薄解析器 → **挂上 `settings_nav` + `settings_content`**。
2. **按 core/custom 模块逐个看**：要用设置页才补该模块的 nav 项、content 树、以及尚缺的 `type`。
3. 无需求不扩；新 `type` / 新页面级槽必须能指回真实用例。

---

## 7. Actions

`POST /api/modules/actions`

```json
{
  "action_id": "my_screener.reindex",
  "module": "my_screener",
  "params": { }
}
```

响应：

```json
{
  "api_version": 1,
  "ok": true,
  "data": {
    "status": "accepted",
    "message": "已提交",
    "job_id": null
  }
}
```

| 规则 | |
|------|--|
| 动作必须事先在模块协议中声明 | 未声明 → 404 |
| 模块未启用 | 409 |
| 长任务 | 可返回 `job_id`，复用现有 job_pipeline 进度协议；本协议不发明第二套进度 |
| 无通用「eval」 | params 只允许声明过的键 |

---

## 8. Conf

`GET /api/v1/modules/{name}/conf` → 合并视图（defaults ⊕ `userspace/system/config/modules/<name>.yaml`），**只含允许暴露给 UI 的键**（模块声明 `ui_exposed`；未登记模块 → 404 `conf_not_exposed`）。

`PUT /api/v1/modules/{name}/conf` body：

```json
{
  "values": { "max_tokens": 512 }
}
```

| 规则 | |
|------|--|
| 只写 userspace override 文件 | 不改模块内 `conf/defaults.yaml` |
| 未知键 / 类型不符 | 400 |
| core/system 也可改 **自己的** 可暴露 conf | 与「不能 disable」正交 |
| 格式迁移 | **非框架责任**（DESIGN 已定）；拒绝合并并报错 |

与 `meta.conf_bind`：子字段以 GET conf / 槽位 value 为初值；FED「保存模块配置」走 PUT conf。  
首个已接：`infra.ai`（`timeout_seconds` / `max_tokens` / `temperature`）。

---

## 9. FED 行为

1. 设置页：官方 tab 仍可硬编码；**合并** `settings_nav` 贡献进左侧 SideNav（按 `order`）。
2. 路由 `/settings/{section}`：若 section 属于协议导航，右侧用 `settings_content?section=` + `SlotItems` / `UiTree` 渲染；官方 section 仍走现有 Panel。
3. 对每个 content item：`ui.type` → 注册表；`meta` 接线（action / conf）。
4. 未知 `type` 跳过（BFF 应已滤）；不用 JSON 编辑器兜底。
5. 模块开关若需要：可在 catalog 或某 content 内用 `switch` + API；`can_disable` 仍以 catalog 为准。
6. 以 `api_version` 为准；错误用 `error.message` / `error.code`。

---

## 10. 后端装配（逻辑分层）

```text
FED
  → BFF /api/modules/*
      → Module Manager（清单 / enabled / health）
      → Locale.t（出站文案）
      → 各模块 SlotContributor / ActionHandler / ConfSchema（协议类）
      → conf 读写（defaults.yaml ⊕ userspace）
```

- **BFF 不深导入** 模块 `constants/`；只经 Facade / 根 `const.py` / 协议接口。
- 贡献者注册：v1 可用「约定方法 + Manager 枚举启用模块」；不做插件式任意 register 路由。

---

## 11. 分阶段

| 阶段 | 交付 | 验收 |
|------|------|------|
| **P0** | 路由骨架 + `catalog` + `enabled` | custom 可开关；清单可读 |
| **P1** | `settings_nav` + `settings_content` 挂进设置页 + 解析器种子 type + 1 样例模块/假数据 | 左侧多一项，右侧能渲染 |
| **P2** | `conf` GET/PUT + `conf_bind`；按模块补 content `type` | 真绑定 userspace |
| **P3** | actions ↔ job_pipeline（若需要） | 长任务可跟进度 |
| **其后** | 更多 slot type；typed `is_enabled` 收敛 | BOUNDARY 验收条 |

**状态：** Module Manager（含依赖/cascade/装配序、位置×package、`activate_custom`）+ Locale + modules UI 已落地；`ntq_external` 在 `core/modules/ntq_external/`；槽位声明式发现（`ui/settings_slots.yaml`）已接；catalog/enabled/slots 出站 `t()` 已接。

---

## 12. 待你拍板的点（草案倾向）

| ID | 问题 | 草案倾向 |
|----|------|----------|
| Q1 | 资源前缀 `/api/modules` 还是 `/api/extensions`？ | **`/api/modules`** |
| Q2 | 设置页槽？ | **已定：`settings_nav` + `settings_content`** |
| Q3 | core/system 是否出现在设置页清单？ | **出现（只读）**，custom 可开关；可用 filter |
| Q4 | conf 与现有 `app_settings` 关系？ | **并存**：全局 app 设置不动；模块 conf 只管模块键 |
| Q5 | section 保存：整段 PUT vs 单字段？ | **`values` PATCH 语义**（只提交脏键亦可） |
| Q6 | 无贡献模块是否仍进 catalog？ | **是**；slots 可无 items |
| Q7 | `api_version` 放根还是只 data 内？ | **根上**，与 `ok` 同级 |
| Q8 | P0 是否等 Manager？ | **形状先定**；实现可先薄扫描，Manager 替换内部 |
| Q9 | `action_id` 放 `ui` 还是 `meta`？ | **`meta.action_id`**（展示与接线分离） |
| Q10 | v1 `type` 表白名单是否再缩？ | 先上表 7 个；可再砍 |

---

## 13. 修订记录

| 日期 | 说明 |
|------|------|
| 2026-03-12 | v0 初稿：路由、DTO、kind、分期、待拍板 |
| 2026-03-12 | v0.1：展示合一为 `ui`（`type`+字段）；接线为 `meta`；`type` 对齐现有组件库 |
| 2026-12-03 | §6.5 按 core 模块按需扩；FED 已补 NumberField + `moduleProtocol` 薄解析器 |
| 2026-12-03 | 设置页槽改为 `settings_nav` + `settings_content`；内容 type 按模块补 |
| 2026-12-03 | BFF 已实现 slots/catalog；首个贡献 `infra.ai` → `section=ai` |
| 2026-12-03 | conf GET/PUT + userspace 覆盖；AI 设置页可保存 |
