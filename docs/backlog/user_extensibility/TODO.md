# 用户扩展能力 — 未完成（指向 0.8.0）

**边界 SSOT：** [BOUNDARY.md](./BOUNDARY.md)  
**约定：** 只记未做；做完删行。有架构结论时补相关模块 `docs/DECISIONS.md`。  
**排期：** 机制向 **0.8.0** 考虑；0.6.x / 当前 cleanup **不阻塞**本专题。

---

## 实现前（文档 / 设计）

- 产出「官方扩展点清单」初稿：strategy / tag / post_process / data_source / data_contract / … 各挂哪些 hooks；标明不可扩展面。
- 列出 UI **槽位** 初稿（列表 / 设置节 / 状态块）；明确不做任意路由与开放 template。
- 厘清词汇：Python `module_info.package` vs 发行/可替换 package（实现时再改声明，见 BOUNDARY）。

---

## 0.8.x 机制（待排期）

- 跨类型 **扩展 registry**：发现根、类型、enabled、兼容、健康；调度只碰启用项。
- 统一失败隔离（坏扩展不拖垮 core；对齐 `ntq_external` 软降级方向）。
- 对扩展承诺的 **稳定 Facade** 面写进文档（或 contracts 索引）。
- （可选）官方 plugin 样板身份与装配约定；**不**以搬迁 `ntq_external` 目录为前置。
- （可选）设置页 / CLI「已装扩展」只读清单——能看见，不做 CMS 式关停一切。

---

## 明确推迟 / 不做

- 全局 event 主扩展路径、任意 UI template 引擎、可关 core 模块。
- SaaS 式远程模块市场（❌ 与本专题无关）。
