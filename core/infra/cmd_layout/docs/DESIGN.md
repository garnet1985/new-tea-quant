# 命令行布局 — 设计

**模块：** `infra.cmd_layout` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 只出字符串

调用方自己拼报告内容。本模块只把标题、表、条形、图标收成可打印字符串。业务指标若算在这里，换一种报告就要改排版模块。

默认字形用 ASCII，是因为同一段输出要在 Windows、Linux、macOS 上都不乱码。图标仍按终端能力在 emoji 和 ASCII 之间切换，调用方不用自己判断。见 [DEC-01](./DECISIONS.md)、[DEC-03](./DECISIONS.md)。

## 一个门面

跨模块只认 `CmdLayout`。实现类不导出，避免调用方绑在 `Title` 或 `BarChart` 上。包根的 `i` 是图标短入口，CLI 里用得极多，所以单独留着，不再加别的便捷函数。见 [DEC-02](./DECISIONS.md)。

标题固定成 h1–h4。banner、分隔线和 section 曾经各写各的，读报告时分不出层级。见 [DEC-05](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
