# Market Rules（`modules.market_rules`）

**模块：** `modules.market_rules` · **版本：** `0.1.0`

**最低支持核心版本：** `>=0.5.0`

按市场提供交易制度规则（涨跌停、手数、卖出限制、费用组件元数据等）。进程内 **mount 一次**，调用方询问当前规则，不在函数间传递 market id。

## 适用场景

- 回测/策略启动时挂载 `china_a_stock` / `hong_kong` / `us_stock`
- userspace 覆盖某市场字段，或新增自定义市场 JSON
- CLI 列出可用市场规则

## 模块依赖

- `infra.project_context`：userspace 配置根路径

## 设计初衷

- **要解决的问题：** 用可扩展 JSON 规则包取代 `market_profile`，并简化调用为挂载式配置。
- **明确不做：** 拉行情；亚日撮合；把规则写进数据表。

## 相关文档

- [快速开始](./QUICKSTART.md)
- [公开 API](./API.md)
- [术语表](./glossary.yaml)
- [架构](./docs/ARCHITECTURE.md)
- [决策](./docs/DECISIONS.md)
- [用户指南](./docs/USER_GUIDE.md)
