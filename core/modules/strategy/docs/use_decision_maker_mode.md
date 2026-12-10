# 使用决策者模式

**对象：** 在已有机会盘点上人机回放选股/仓位（CLI `sd` / UI 第四步）。**不是** `sim` 三层自动回测。

## 前提

- 已完成机会盘点，且通常已跑过投资模拟（UI 第四步要求）  
- 会话基于某个 enum version 交互  

## Agent

默认 POC / 自动回测走 `enumerate` → `price_factor` → `portfolio`，**不要**主动进决策者会话，除非用户明确要求「决策者模式 / 自己选仓回放」。

细节与边界见模块 `USER_GUIDE.md`「决策者模式」长文；设计背景 `docs/notes/DECISION_MAKER.md`。
