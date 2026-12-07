# slice_based 算法（权威约定）

**模块：** `modules.backtest_engine` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

**地位：** 本文是 `slice_based` 的**算法单一事实来源（SOT）**。  
**若代码与本文冲突：以本文为准，改代码。不做兼容旧路径。**

---

## 0. 问题

全截面 per-entity 数据可能远大于可用内存。按片从 DB 装载/释放；global 全量常驻。

---

## 1. 禁止

- task 开头一次拉满全窗 per-entity  
- N 个正式片只读 1 次 DB  
- UX 硬上限偷改 `min_required` / `W_need`  
- 用探针空转期的读算比定 queue（不可靠）  
- 用 RSS Δ **定宽**（只可日志；定宽只认可复现的 payload 步行尺寸）  
- 把 `R` / `N` / `slice_open_days` 写入策略 settings 或 `execute_fp`  
- 模块级 export 的自由函数充当算法入口（算法挂类）  
- Strategy 感知 / 记录 / 驱动调度状态（窗宽、reader、queue、进度）

---

## 2. 探针（定宽可复现）

```text
W_probe = W_need（调用方传入；缺省回落到 min_required_records / 20）
装载宽 = W_probe 的一小块真实数据（全 entity）
→ probe_mb = max(walked_payload_MB, entity_floor, 0.1)
  （RSS Δ 只打日志，不参与定宽）
  （过小用保守 floor 抬高 probe_mb → 更窄片，禁止回退默认 1MB/天）

规划用 probe_mb' = probe_mb * PROBE_PLAN_SAFETY（默认 1.1，偏保守）

若 budget * 0.8 < 2 * probe_mb' → 直接 fail
  （有回溯时算侧至少 2 片；0.8 作用在预算上）

mb_per_point = probe_mb' / W_probe
```

`t_load` / `t_compute` 可记日志，**不**用于初始 queue。

`W_need` 由 Strategy **运行时**从已进 `execute_fp` 的字段派生（`min_required_records`、声明指标 `length`、`core`/`data` 显式 lookback），**不写回 settings**。

---

## 3. 峰值常驻结构（OOM 用峰值）

| 符号 | 含义 | 怎么定 |
|------|------|--------|
| `compute_slices` | 算侧滑动窗 | 有回溯时 **2**（写死） |
| `R` | 并发 reader（在读、尚未入队也可占 1 片） | 上限 `max(0, cores - reserved - 1)`；内存紧时可降到 **0** |
| `N` | queue 中已就绪片数上限 | 初值见 §4；运行中真片再调；可 **0** |
| `peak_slices` | 峰值上界 | **`compute_slices + N + R`**（即 `2 + N + R`） |

`R=0`：compute 进程内同步 `load_window`（串行装片，合法）。

---

## 4. 初始 plan（内存优先；可降 R）

```text
R_cap = max(0, cores - reserved - 1)
W_need = 调用方传入的历史需求（≥1）

for R in R_cap … 0:                 # 先尽量保留并发，不够再降 reader
  for N in R … 0:                   # 同 R 下优先较大 N（偏多预读）
    peak_slices = 2 + N + R
    width = floor(budget * 0.8 / peak_slices / mb_per_point)
    if width >= W_need:
        return Plan(width, queue=N, readers=R, peak_slices)

fail：内存不足以按当前回望与宇宙安全装载切片
  （即使关闭预读 R=0,N=0、peak=2 仍 width < W_need）
  文案建议：更大周期 K 线 / 股票采样 / 降低回望相关参数
  （可陈述「内存不足」；不要建议用户加内存）
```

- 片宽 **无 UX 上限**  
- 成功时 `width ≥ W_need`  
- `R`/`N`/`width` 只进运行日志与报告，**不进** `execute_fp`

---

## 5. 运行中调 N（真片读算比）

片宽 **与 R 冻结**。每片（过空转、有真实业务后）更新：

```text
N_ideal = ceil(t_load / t_compute)
N_max   = floor(budget * 0.8 / slice_mb - 2 - R)
N       = clamp(N_ideal, 0, N_max)
```

内存不够追比值 → 接受算侧空等；不得为加大 N 突破预算或改片宽 / R。  
跑中若实测片内存明显高于规划 → 先降 N；仍超则中止并走 §4 同类建议文案。

---

## 6. 数据分层与滑动窗

- **per-entity**：按正式片 IO（含 lookback = `W_need` 开市日）；峰值按 `peak_slices`  
- **global**：全窗常驻（GDP/日历/list…）  
- **算侧**：至少片1+片2 ready 再算；滑出 lookback 后释放旧片  
- **tracker / session_state**：常驻，不随片释放  

slice_based **不保证**「用尽上市以来全部历史」；固定声明回望才是合同。更长历史用 tag（entity 全历史）再注入，或 `entity_based`。

---

## 7. 进度

探针/首包双片就绪后出第一次进度；之后按正式片完成汇报。禁止全窗一次加载导致长时间卡在 15%。

---

## 8. 分工

| 谁 | 职责 |
|----|------|
| **BE** | 探针、§4/§5 plan、`SliceReaderPool`、`SliceOrchestrator`（窗切分 / lookback 装载 / prefetch / 进度 / 活队列 N）、多进程按片调度；装数经注入回调 |
| **Strategy / Tag** | 派生 `W_need` 传入 plan；经 `RunCallbacks.load_per_entity_window` 注入按片装数；task 开头 `load_globals`；按日业务 / asof；只消费 `init["entity_contracts"]`；**不**驱动 reader / queue / 进度 |

调用方装载入口（常见实现：`JobBundleLoader`，经 `RunCallbacks` 注入 BE）：

- `load_globals(payload)` — task 开头；shm 常驻（callback / executor）  
- `load_per_entity_window(payload, start=, end=)` — 每个正式片一次 DB 读（含 lookback）；由 BE `SliceReaderPool` 调用注入函数  
- `load(payload)` — **仅** entity_based 全窗路径  

算法入口：`SliceMemoryPlanner`（类方法），见 `core/schedule/slice_based/slice_width.py`。  
调度入口：`SliceOrchestrator` / `SliceWorkerExecute`。  
内存探针入口：`SliceProbe.measure_probe_mb`（plan 前）。  
活队列 N：`SliceReaderPool.refine_queue_from_samples`（head 采样后）。

---

## 9. 不变量

1. `peak_slices = compute_slices + N + R`（默认 `2 + N + R`；极限 `2`）  
2. 探针 fail：`budget*0.8 < 2*probe_mb'`  
3. 初始 N 不依赖探针读算比  
4. N 正式片 ≥ N 次 per-entity DB 读  
5. 无 UX 硬上限；装不下报错（§4 文案）  
6. R>0：reader 走 ProcessPool（`SliceReaderPool`）；就绪队列深度 = N；主进程只取结果  
7. R=0：compute 进程内同步 `load_window`（合法串行装片）  
8. Strategy 不持有调度状态；调度结果不进 `execute_fp`  

---

## 相关文档

- [ARCHITECTURE.md](./ARCHITECTURE.md)  
- [API.md](../API.md)  
