## 扫描当前机会

- 先 `check_scan_readiness`；门禁未过 → 解释并问是否更新数据。
- 同意更新：本 lane renew 或 `handoff_work` 到 `data_ops`，完成后再 `start_strategy_job`（`job=scan`）。
- 结束后 `read_report`（`kind=scan`）；不要编造名单里没有的股票。
- 扫描机会为 0：先改条件、`strategy_ops`（`action=validate`）、重扫、再读报告，一次说清。
