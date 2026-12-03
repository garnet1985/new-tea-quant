# 用户扩展能力 — 未完成（指向 0.8.0）

**边界：** [BOUNDARY.md](./BOUNDARY.md)  
**设计 SSOT：** [DESIGN.md](./DESIGN.md)  
**排期：** 向 **0.8.0**。语义澄清已基本收口。

---

## 现在（文档）

- [x] 主要开放问题已拍板（见 DESIGN「已拍板」）
- [x] D1/D3：`module_info` 为字段 SSOT；core/system version 一致 = 发行 core；文档文首对齐
- [x] Hooks：协议基类可继承 + 扩展点清单文档；info 仅轻量声明
- [x] 回写 `CORE_MODULE_STANDARDS` 指标 4/11 + `module_info` 模板 + 文档规范文首字段名
- [ ] 官方扩展点清单空表（可很短）
- [x] 存量 core `module_info` 对齐 0.6.0 新 schema；旧 changelog → `docs/changelog_history.yaml`
- [x] 各模块脚手架：`locale/en/messages.json`、`conf/defaults.yaml`、`constants/`（勿用 `const/` 包名）
- [x] **分批抽取 conf/constants**：必要可调项 → `conf/defaults.yaml`（模块内薄加载）；内部常量 → `constants/`；跨模块常量/枚举 → 根 `const.py`
- [ ] 余下深层字面量 / agent·BE·setup 大块：择机续抽（见 module_cleanup backlog）
- [ ] **locale 文案抽取**：等 Locale 运行时；FED 壳文案等 BFF 协议
- [ ] `devcli.py p` 按新字段校验
- [ ] 实施：Manager + Locale 运行时 → conf override → BFF/UI

---

## 实施主线

1. Module Manager + Locale  
2. 存量 info + locale 分批  
3. conf + override  
4. BFF/UI 协议 + 最小 UI  

---

## 明确推迟 / 不做

- 可关 core/system；`optional`；框架 conf 自动迁移  
- 全局 event / 任意 UI template / 远程模块市场  
- locale 格式化；agent wiki 首期 i18n  
- Apache / ntq 商用 license；ntq 迁 custom  
