# Indicator 架构文档

**模块：** `modules.indicator` · **版本：** `0.2.1`

**最低支持核心版本：** `>=0.5.0`

## 依赖（结论）

`modules.indicator` 公开 **`Indicator`** 与 **`field_naming`** 子模块：类方法集合，**延迟导入** **`pandas_ta_classic`**，将业务侧 **K 线字典列表** 转为 **OHLCV DataFrame / close Series**，调用 TA 库函数后把结果序列化回 **Python 原生列表**，供策略与标签在无 DataFrame 的代码路径上使用。
- **不 fork** TA 实现，保持与 **pandas-ta-classic** 行为一致。
- **输入统一**为 `List[Dict]`（与 DataManager K 线行结构接近）。
- **失败可观测**：异常记日志并返回 **`None`**（不抛给调用方，见实现）。
- **落盘字段名**：`field_naming` 负责 alias / 默认名 / `validate_indicators_config`；`compute` / `compute_batch` 在调 TA 前剥掉 `alias`。

实现：`core/modules/indicator/core/indicator.py`（计算）、`core/modules/indicator/core/field_naming.py`（命名与校验）。类型：`contracts.BatchIndicatorResult`。

见 `module_info.yaml`（无 NTQ 模块依赖）；运行需 **pandas**、**pandas-ta-classic**。

---

## 职责与边界（结论）

**职责（In scope）**

- 单股票（或单序列）上的指标数值计算与格式转换；指标配置字段命名约定。

**边界（Out of scope）**

- 不负责拉 K 线、不负责持久化指标序列、不负责多标的批处理调度（由调用方循环或上层模块负责）。
- 与 `data_manager` 的 `sys_data_stock_indicators`（基本面日表）无关。

---

## 架构图

```mermaid
flowchart LR
  K[List Dict klines]
  CFG[indicators_cfg]
  FN[field_naming]
  C[Indicator.compute / compute_batch]
  TA[pandas-ta-classic]
  OUT[List or Dict lists]
  ROW[apply_batch_to_rows]
  CFG --> FN
  FN -->|strip alias / validate| C
  K --> C
  C -->|close / OHLCV / 宽表| TA
  TA --> OUT
  OUT --> ROW
  FN --> ROW
```

---

## 相关文档

- [用户指南](./USER_GUIDE.md)
- [API.md](../API.md)
- [可用指标表](./AVAILABLE_INDICATORS.md)
- [术语表](../glossary.yaml)
- [决策](./DECISIONS.md)
