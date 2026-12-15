# Indicator — 设计

**模块：** `modules.indicator` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。指标名和参数对照见 [AVAILABLE_INDICATORS.md](./AVAILABLE_INDICATORS.md)。

---

## 不自己写公式

均线、RSI、MACD 的种类很多。自己维护一套公式，升级后很容易和常见看盘软件差一截，策略作者会对不上数。所以计算用 `pandas-ta-classic`，这里只负责把 K 线送进去、把结果接回来。复权在上游已经做好，这里不再改价格。见 [DEC-01](./DECISIONS.md)。

算完不在这里缓存。窗口和参数组合太多，缓存容易用错一份旧结果，也占内存。要复用由策略或标签自己留。见 [DEC-02](./DECISIONS.md)。

名字写错、长度不够时返回空，并记日志，不把整次扫描打断。调用方必须把空值当成「还不能用」。见 [DEC-03](./DECISIONS.md)。

RSI 和一批均线只看收盘价。有的序列没有高低价，不必为了这些指标去凑一套完整 K 线。见 [DEC-04](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
- [可用指标](./AVAILABLE_INDICATORS.md)
