# Trace — 快速开始

**模块：** `infra.trace` · **版本：** `0.6.0`

**最低支持核心版本：** `0.6.0`

最短路径：询问同意后立刻上报一条事件。

---

## 最小示例

```python
from core.infra.trace import Trace

Trace.ask_permission(source="cli")
Trace.track("install.complete", {"success": True})
```

**预期结果：** 同意后事件立刻 POST；失败则入本地 queue，可由 `Trace.send` 或后台 drain 重试。

入队后再发送：

```python
Trace.queue("app.session_start", {})
print(Trace.send(budget="standard"))
```

---

## 改上报地址

- **改官网地址：** 在已安装 userspace 中编辑 `modules/ntq_external/conf/site_target.py`（根 URL / `trace_url()`）；或 env / membership 覆盖（该包随 `userspace.zip` 下发，不在 git 树）
- **不改代码覆盖：** 环境变量 `NTQ_TRACE_ENDPOINT`，或 `userspace/system/config/trace.json` 的 `target_url`

---

## 下一步

- [API.md](./API.md)

```bash
python3 -m pytest core/infra/trace/__test__/test_api.py -q
```
