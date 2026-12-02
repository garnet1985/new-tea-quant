# Circulating Data Contract — 未完成

**Phase 1 / Phase 2 主线已完成。**  
历史计划：[PHASE1_PLAN.md](./PHASE1_PLAN.md)、[PHASE2_PLAN.md](./PHASE2_PLAN.md)。  
模块现状：`data_contract` / `data_manager` 的 ARCHITECTURE · DECISIONS · CONCEPTS。

约定：只记未做；做完删行。

---

## 明确不做（备忘）

- 系统 key 默认不实现 `save`；tag 写仍在 tag 模块  
- 不强制一切 DB 访问走 contract  
- 默认只要 upsert；区间 replace / sync delete 另议  
- 可选 glossary / Facade 实例方法枚举测 / 再剪 DM 空壳：已扫无空 public 方法，不单开项  
