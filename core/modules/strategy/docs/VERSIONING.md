# Simulation versioning

**状态：** 现行规格（2026-09-03）  
**编号决策：** [DECISIONS.md](./DECISIONS.md)（D15–D40）

一次完整回测 = 一个 version（enum / price / portfolio 共享该号）。日常编辑 SOT 是 `settings.py`；没有「发布策略」、没有工作台 DB 与磁盘双轨。

---

## 1. 用户动作（一张表）

| 动作 | 改 `settings.py`？ | 写哪个 `{vid}/`？ | 说明 |
|------|-------------------|-------------------|------|
| 打开 / 对比 version | 否 | 不写 | 只换报告。列表只暴露主号（纯数字） |
| 恢复配置 | 是（显式确认） | 不写产物 | 把 `{vid}/settings.json` 写回 `settings.py`；**不** 把 `scope.json` 的股票池写回运行时 |
| Run（`se`/`sp`/`so`） | 工作台会先 Persist 草稿 | 主号 `(execute_fp, env_fp)` 命中或新建 | 只分配整数主号；与选中号无关 |
| 归因（`sea`/`spa`/`soa`） | 否 | 主号或副本 `{vid}-attr{n}` | 须先有主 version；对照格写副本，不 bump `next_version_id` |
| 滚动对照（`sr`） | 否 | 主号下的 `{vid}-roll{n}` | 须三层都完成；窗口不占主号、不占 `{vid}-attr{n}`；报告在 `{vid}/rolling/` |
| 强制重跑（`ignore_cache` / `--force`） | 同上 | **同一 id**（命中键不变时） | 跳过 cache；主号/副本各自复写。**不** 为同一双指纹再开号 |
| 手动删除 | 否 | 删该 `{vid}/`（可含副本） | CLI `sdv` / BFF `DELETE …/cache` |

主叙事：老 version 目录在当前环境下只读；Run 永远读当前 `settings.py` + 今天的股票池。归因与回测分开；无主号则拒绝归因。

---

## 2. 磁盘布局

```text
{strategy}/results/simulations/
  meta.json                         # 索引：next_version_id + registry
  {vid}/                            # 主号：纯数字；仅 se/sp/so 分配
    settings.json                   # 当时完整运行 settings（恢复用）
    effective_settings.json         # 白名单投影；不含 entity_ids
    scope.json                      # { entity_ids, start_date, end_date }
    enum/ | price/ | portfolio/
      runtime_env.json              # 该步完成标记
      analysis/                     # 与该步同生共死（战役内部切片）
    rolling/report.json             # 滚动对照，挂在这个主号上
  {vid}-attr{n}/                    # 归因副本：不进 UI 列表、不 bump next_version_id
    …同上…
  {vid}-roll{n}/                    # 滚动窗口：不进 UI 列表、不 bump next_version_id
    …同上…
```

`meta.json`：

```json
{
  "next_version_id": 4,
  "strategy_name": "demo/regression/rsi/rsi_v1_baseline",
  "last_updated": "...",
  "registry": {
    "1": {
      "created_at": "...",
      "updated_at": "...",
      "execute_fp": "...",
      "env_fp": "...",
      "engine_version": "...",
      "steps": {"enum": "ok"}
    }
  }
}
```

约定：

- registry key 即 version id（`"3"` 或归因副本 `"3-attr1"`，不是 `"v3"`）。条目内不重复存 `version_id`。
- 主号：`isdigit()`；归因副本：`{parent}-attr{n}`（`n≥1`）；滚动窗口：`{parent}-roll{n}`。registry 可带 `kind=replica` 或 `kind=rolling`，以及 `parent_version_id`。删主号时这两组一起删。
- UI / `list_version_ids` 只暴露主号；指纹匹配主号也只扫主号。
- 指纹平铺为 `execute_fp` / `env_fp`；无 `fingerprint_index`，命中时线性扫 registry。
- `{vid}/` 身份归档三步共享、同身份只写一次（force / 补步不覆盖归档文件）。
- 步骤完成：registry `steps.{kind} = "ok"`；磁盘兜底 `{vid}/{step}/runtime_env.json`。

旧布局 `simulations/enum/N/` 不读、不迁移。删掉 `results/simulations/` 后重新跑。工作台快照只认磁盘 `meta.json`，不再读已删除的 `sys_strategy_workbench_snapshot`。

---

## 3. 两种指纹

划分标准：改 settings（或这次回测的 scope）能不能回到同一身份，不是「会不会影响结果」。

| | `execute_fp` | `env_fp` |
|--|--------------|----------|
| 含义 | 这次回测可逆的全部执行输入 | 用户改 settings/scope 回不去的环境 |
| 内容 | 白名单 settings ⊕ `scope.entity_ids`（排序后）。区间已在 `simulation` 内 | NTQ/core 版本、hooks 源码、当前库身份（类型，以及 MySQL/PostgreSQL 的主机、端口、库名，或 DuckDB 各域文件路径）、data_contract 映射。账号和密码不进指纹 |
| 白名单 | `strategy_settings/execute_fp_whitelist.py` → `StrategySettings.extract_execute_settings` | `FingerprintCalculator.to_env_fingerprint` |

不引入第三种 fp。`entity_ids` 只进 `execute_fp`，不要双边哈希。

胶囊「设置已变更」**只比** canonical effective（settings 投影 vs 当前选中 vid 的 freeze），**不比** 整个 `execute_fp`。股票池漂移会换号，但不是用户改了设置。

非 execute 字段（现有方向）：`meta` / `is_enabled` / `scanner` / `enumerator` / `analysis`。白名单 section 内的 UI 草稿 key 必须从投影剔除。

---

## 4. 何时换号

| 条件 | 行为 |
|------|------|
| 当前 `execute_fp` + 当前 `env_fp` 已有条目 | 命中该 vid（强制重跑则重算写入同一 vid，清下游） |
| settings 白名单变了 | `execute_fp` 变，新 vid |
| 只变 scope（解析出的股票池）settings 没改 | `execute_fp` 变，新 vid；胶囊不必报「设置已变更」 |
| env 变了，当前 env 下尚无该 `execute_fp` | 新 vid；旧 vid 留作档案 |
| env 变了，当前 env 下已有该 `execute_fp` | 命中新 env 那个 vid；旧 env vid 不动 |
| 只改非 effective 字段 | 不换号 |
| 只切换选中 version、未恢复、未跑 | 只换报告 |

被动变化（切步填默认、migrate、pprint、`1` vs `1.0`、空 `{}`）必须被 canonicalize 吃掉。

`env_invalid`：registry 存盘 `env_fp` ≠ 当前运行环境。该目录禁止 cache hit / 补步 / 写入；报告仍可打开、对比、恢复进 `settings.py`。Run 仍走当前 settings + 当前 env，**绝不写回**失效目录。UI：「环境已更新 / 仅供查阅」指产物只读，不是「不能跑」。

---

## 5. 清理（按 `env_fp` 整组）

- **当前 `env_fp`：** 工作集。组内所有 version 都留着，不按号抽。
- **过时 `env_fp`：** 档案。最多留 `data.json` → `retention.simulation_results_max_stale_envs`（可被 `userspace/system/config/data/data.json` 覆盖，默认 5）。超出则删 **最旧的那一组**（按组内最小 version 号），simulation `{vid}/` 与对应 `results/attribution/{n}/` 一起走。
- `simulate` 与战役结束时自动 prune。开新号不再因为份数触顶而拒绝。
- 手动删除：CLI `sdv` / BFF `DELETE …/version/:id/cache`。没有 pin。

---

## 6. 恢复 vs 股票池

恢复只写 `settings.py`，不把历史 `scope.json.entity_ids` 设为当前运行股票池。下一次 Run 用今天的 `GlobalEntityCache.get_stock_list()` 算 `execute_fp`。池子若与当年不同，会开新号，不会覆盖旧报告。要「按当时那份配置跑」，恢复后再 Run 即可；要「按当时那批股票」，目前没有单独 Replay，池子漂移会自然开新 vid。

---

## 7. 代码锚点

| 区域 | 路径 |
|------|------|
| 指纹 | `core/services/fingerprint/fingerprint.py` |
| 白名单 | `engines/shared/services/strategy_settings/execute_fp_whitelist.py` |
| simulate / 强制重跑 | `core/strategy.py` → `Strategy.simulate` |
| registry / `{vid}/` | `core/services/artifacts/version_meta.py` |
| cache hit | `core/services/artifacts/version_cache.py` |
| 过时 env 整组清理 / 删除 | `core/services/artifacts/retention.py` |
| 工作台 Run | `core/bff/APIs/strategy/routes/runner/workbench_run.py` |
| 恢复 settings | `core/bff/APIs/strategy/routes/settings/apply.py` |
| 快照读模型 | `core/bff/APIs/strategy/helpers/workbench_snapshots.py` |
| HTTP | [BFF strategy.md](../../../bff/docs/routes/strategy.md) |
| 公开 API | [API.md](../API.md) |

---

## 8. 相关文档

| 文件 | 角色 |
|------|------|
| 本文 | **现行叙事 SOT** |
| [DECISIONS.md](./DECISIONS.md) | 编号决策（D15–D40） |
