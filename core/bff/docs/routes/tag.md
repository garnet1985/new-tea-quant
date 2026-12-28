# Tag 控制台 BFF：`routes` 编排

**模块：** `bff` · **版本：** `0.2.2`

**最低兼容核心版本：** `>=0.5.0`

契约与字段语义以 [`core/ui/fed/src/pages/tagPage/API.md`](../../../ui/fed/src/pages/tagPage/API.md) 为准。

## HTTP 前缀

- 蓝图注册：`url_prefix='/api'`（`core/bff/app.py`）。
- 完整 URL = **`/api`** + 下表路径。

## 目录

```text
core/bff/APIs/tag/
  api_base.py
  helpers/tag_catalog.py
  helpers/tag_visualization.py
  routes/
    catalog/     # T1-01
    runner/      # T1-02/03 + tag_run 薄壳
    visualization/  # T1-07
```

进度落盘经 Tag Facade（`get_run_progress` / `seed_run_progress` …）；BFF `tag_run.py` 只做锁 / lease / 线程。

## 原则

- **编排层（routes）**：解析路径/query、调用 implementer、返回 `ok` / `error`。
- **列表**：`helpers.TagCatalog.fetch_page`。
- **执行**：BFF `TagRunLauncher.trigger` → `start_now` 后台 `Tag().execute`；进度经 Tag Facade。
- **第 1 层互斥（tag↔tag）**：进程内 tag run 锁。
- **第 2 层互斥（全局 pipeline）**：`pipeline_lease`。
- **Progress 文件**：`userspace/system/.ntq/tmp/progress/tag-run/{tag_key}__{job_id}.json`；轮询只读。

## T1 路由 × 编排步骤

| T1 | 方法 | 路由 | 归属 | 编排摘要 |
|----|------|------|------|----------|
| T1-00 | GET | `/v1/runtime/pipeline` | **platform/runtime**（非本包） | `JobPipeline.get_running_job()`（message 含 `job` + 兼容 `busy`） |
| T1-01 | GET | `/v1/tags/list` | `routes/catalog` | `TagCatalog.fetch_page` |
| T1-02 | POST | `/v1/tag/<path:tag_key>/run` | `routes/runner` | `TagRunLauncher.trigger` → `ok` / **409** |
| T1-03 | GET | `/v1/tag/<path:tag_key>/run/progress` | `routes/runner` | `Tag.get_run_progress` → `ok` / **404** |
| T1-07 | GET | `/v1/tag/<path:tag_key>/visualization` | `routes/visualization` | `TagVisualization.fetch` → `ok` / **404** / **500** |
