# BFF

`core/bff` 是顶层特殊模块（非 `core/modules` 形态）：FED 的 Flask BFF——HTTP 编排与 UI DTO，调用 `core.modules` / `core.infra`。
**无**对外 Python Facade / `contracts` / 根目录 `API.md`；元数据见 [`module_info.yaml`](module_info.yaml)。

HTTP 路径与响应契约优先以 FED 各页 `API.md` 为准（策略域暂无 FED `API.md`，见 [`docs/routes/strategy.md`](docs/routes/strategy.md)）。本模块文档只保留架构与编排索引。

## 适用场景

- 浏览器经 `/api` 访问策略 / 标签 / 数据源 / 安装与设置 / 助理
- 生产模式由本进程托管 FED `build` 静态资源

## 启动

仓库根目录：`python -m core.bff.app`。监听地址与端口见 `conf.py`，也可用环境变量 `NTQ_BFF_HOST` / `NTQ_BFF_PORT`。`BFF_THREADED=0` 可关掉多线程。开发时 FED 通常走 `npm start`（另一端口），依赖 CORS 白名单；换端口要同步改 `conf.py` 里列出的源。生产模式托管 `core/ui/fed/build`：先 `npm run build`，或由开发命令挂载；静态资源未就绪时 `/` 返回 JSON 提示。

## 维护时注意

- 不要把 BFF 当 Python 库 import。领域逻辑在 `core.modules` / `core.infra` 的门面。
- 安装向导的 `db_connection` / `import_data` 会独占 DuckDB。BFF 拉起子进程前会释放本进程持有的连接。
- 策略工作台进度轮询用 `GET …/run/progress`，不要再用已移除的逐步 `…/<step>/progress`。
- 开跑请求体只认 `force_refresh`，不再接受旧字段 `is_force`。

HTTP 路径分组见 [`docs/GROUPING.md`](docs/GROUPING.md)。

## 相关文档

- [术语表](glossary.yaml)
- [架构与分层](docs/ARCHITECTURE.md)
- [业务域分组](docs/GROUPING.md)
- [路由编排索引](docs/ORCHESTRATION.md)
- [各域路由](docs/routes/)
