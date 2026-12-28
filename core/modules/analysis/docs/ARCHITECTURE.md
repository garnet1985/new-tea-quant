# Analysis — 架构

**模块：** `modules.analysis` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

本模块提供**无 I/O** 的统计/ML 原语：调用方（主要是 `modules.strategy` analyzer）组装对齐列向量后传入，本模块只做数学并返回结构化 `dict`。不读 `simulations/`、不写报告文案。

---

## 职责与边界（结论）

**负责**

- 分桶、Spearman、逻辑回归 / OLS、两次 run 摘要对照、可选 XGBoost+SHAP
- 经 `Analysis.Classical` / `Analysis.ML` 暴露唯一对外入口形状

**不负责**

- 读策略产物、调度回测（`modules.backtest_engine`）
- 三层 simulate / 报告编排（`modules.strategy`）
- 全市场因子库、滚动 IC（未来 factor 模块）

---

## 架构图

```mermaid
flowchart TB
  Caller[strategy analyzer / 脚本] --> Analysis
  Analysis --> Classical[Analysis.Classical]
  Analysis --> ML[Analysis.ML]
  Classical --> Uni[core/classical/univariate]
  Classical --> Multi[core/classical/multivariate]
  Classical --> Cmp[core/classical/run_comparison]
  Classical --> Prof[core/classical/column_profile]
  ML --> XGB[core/ml/xgb_*]
```

实现细节留在 `core/`；跨模块禁止 deep-import 上述子模块。

---

## 主路径

本模块不读回测结果，也不写报告句子。调用方先把对齐好的数字列准备好，这里只做计算。

```mermaid
sequenceDiagram
  participant Analyzer as strategy analyzer
  participant Analysis
  Analyzer->>Analyzer: 读产物，对齐列
  Analyzer->>Analysis: Classical 或 ML
  alt 样本够且列对齐
    Analysis-->>Analyzer: status ok 与结果
  else 列长不一、样本太少或缺少可选库
    Analysis-->>Analyzer: status skipped 与原因
  end
  Analyzer->>Analyzer: 把数字写成报告
```

认哪些输入、用什么方法解释、要不要按三层各写一份，还没拍板。所以这里没有「对一次回测做归因」这一个入口，只有分桶、相关、回归、两次运行对照，以及可选的树模型。

---

## 依赖（结论）

- 运行时：`numpy`（classical；部分路径可选 `scipy`）；ML 子集另需 `xgboost`（及可选 `shap`），缺则 `skipped`
- NTQ 模块依赖：无

---

## 相关文档

- [README](../README.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
- [设计](./DESIGN.md)
- [决策](./DECISIONS.md)