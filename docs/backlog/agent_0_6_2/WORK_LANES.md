# Agent work 二次分流（lanes）

**状态：** 分类已对齐；Nav 仍出大门类 `work`，细分用 Task.kind / lane，不拆 Nav。  
**相关：** [NAVIGATOR_INTENTS.md](./NAVIGATOR_INTENTS.md) · Custom 内容契约 [`../user_extensibility/CUSTOM_MODULE_CONTENT.md`](../user_extensibility/CUSTOM_MODULE_CONTENT.md)

---

## 原则

- Navigator 对外保留 **`work`**；二次分流挂在 work 内（Task.kind / lane）。
- **作用域**决定写哪里：运算资产 vs custom 模块 vs 全局配置，三者不要混。

---

## Lanes

| Lane | 做什么 | 写/改哪里 | 不是 |
|------|--------|-----------|------|
| `strategy` | 建改跑策略、settings、扫描相关 | `userspace/strategies/` | custom 模块包 |
| `tag` | 建改跑标签 | `userspace/tags/`（运算资产） | custom 模块包 |
| `data_ops` | renew、预览、只读数据面操作 | 运行时 / 库；一般不新建扩展包 | 建表/建契约 |
| `data_ext` | 建表 / 源 / 契约 / 后处理 adapter·编排 | **某个启用的 custom 模块**子树（见 CUSTOM_MODULE_CONTENT） | 扁平 `extensions/` 新写；strategy/tag |
| `config_ops` | data.json、markets 覆盖、database 等 | `userspace/system/config/` | 塞进模块包 |

**`data_ext` 作用域 = custom 模块**（不是全局 `userspace/extensions/`）。关模块后该包贡献退出发现。

**本期不做：** `series_relation` 迁入模块；custom 内 agent tools。

---

## 与工具的关系（摘要）

- 已接「动手」工具 ≈ strategy / tag / data_ext（表·源·契约·后处理）/ data_ops（renew·预览）。
- 脚手架与 agent 写路径：`data_ext` 必须带 **目标 `module`**（custom 模块名）；不读不写扁平 extensions 表/契约/源/后处理。
