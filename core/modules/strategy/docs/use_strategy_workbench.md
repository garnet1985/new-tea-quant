# 策略工作台用法

**对象：** Web「制定策略」日常调参看图。改钩子逻辑仍要改磁盘 `strategy.py`。

## 路径

1. 顶栏 **制定策略** → 选策略进入  
2. 左侧改暴露的 settings；**打开文件夹** 改 `strategy.py`  
3. Stepper：机会盘点 → 价格回测 → 投资模拟 →（可选）决策模拟  
4. 点开始模拟会写回 settings 再跑；指纹变才新 version  

## 注意

- UI **不能**从模板一键新建；新建用 `python cli.py -n my_strategy` 或 [write_strategy.md](./write_strategy.md)  
- 扫描读的是磁盘当前 `settings.py`，无单独「发布」  
- Agent 写盘/开跑不依赖本页；本页给人用  

报告解读见 [read_backtest_report.md](./read_backtest_report.md)。
