# CLI — 决策

**模块：** `modules.cli` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。

---

## DEC-01：设计点 1：双入口，不合成一个二进制

- **采用：** 保留 `cli.py` 与 `devcli.py`，实现都在 `modules.cli`。
- **理由：** 受众与别名表本就不该强行合并。
- **放弃了什么：** 合成一个入口，用子命令区分用户和开发。
- **影响：** 调用方记住两个入口；实现共享 `Cli.shared`。

---

## DEC-02：设计点 2：只导出（export）门面类 `Cli`

- **采用：** `__all__ = ["Cli"]`；调用一律 `Cli.user.*` 等。
- **理由：** 对齐核心模块准则；测试只钉门面类。
- **放弃了什么：** 同时导出 `main`、`expand_argv` 等自由函数。
- **影响：** 无函数式兼容层。

---

## DEC-03：设计点 3：shared 是 namespace，不是独立产品

- **采用：** 短名字展开和帮助判定挂在 `Cli.shared`。
- **理由：** shared 只服务双入口，不是第三套 CLI。
- **放弃了什么：** 把 shared 做成独立包或第三个入口。
- **影响：** 公开面仍只有 `Cli`。

---

## DEC-04：设计点 4：删除 `infra.devcli` 与无兼容层

- **采用：** 删掉独立的 `infra.devcli` 包和旧的自由函数导出。
- **理由：** 核心模块不保留向后兼容 proxy。
- **放弃了什么：** 旧 import 仍可用的兼容代理。
- **影响：** 一律 `from core.modules.cli import Cli`。

---

## DEC-05：设计点 5：短别名与 bootstrap 行为

- **采用：** 用户和开发各自一张短名字表，共用展开函数。用户入口在非虚拟环境且存在 `venv/` 时切进去；开发入口不做同等启动检查。
- **理由：** 与双入口决策一致。同一短名字可以意思不同。
- **放弃了什么：** 全局一张短名字表。
- **影响：**
  - 首 token 在表中则替换为长命令，再交 argparse；空 argv / `-v` / `--version` → `version`
  - dev 的 `pack` 可经 `after_expand` 支持 `-core_vX.Y.Z` → `--version X.Y.Z`
  - pack 以各模块 `module_info.yaml` 为版本 SSOT：检查 `name`、changelog、文档文首 `**版本：**` / `# Version:` / `最低兼容核心版本`；非 `--check-only` 时按 SSOT 改写文首
  - user bootstrap：非 venv 且存在 `venv/` 时 `os.execv` 重入；非 early 命令按需 `install.py`；early 含 `update` / `version` / 策略 import|export、help、`-n` 新建等

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
