"""意图金标。

- ``level1``：总门 intent（``GOLD_CASES`` 回归底线，``PROBE_CASES`` 边界探针，``LEVEL1_CASES`` 全量）
- ``harness``：GOLD/TRAP 的 A/B 评测（regex 底线 vs 纯模型）
- ``probe``：PROBE 探针 CLI（含 pending / 会话态用例）
- ``work`` / ``explain`` / ``search`` / ``redline`` / ``resume`` / ``chat`` / ``feedback``：二级 nav
- ``advice`` 入口固定 ``advice/local_scan``，没有分支金标
- ``identity`` / ``unknown`` 没有二级 nav
"""
