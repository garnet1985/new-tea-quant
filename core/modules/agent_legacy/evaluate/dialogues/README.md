# 对话链路用例

按阶段分子目录，先测分流再测执行，**先管链路、不管回复内容**。

| 目录 | 阶段 | 状态 |
|------|------|------|
| `nav/` | Navigator：意图 → action 队列 | 进行中 |
| `work/` | work lane / 写改 / 开跑 | 预留 |
| `explain/` 等 | 各 action 深链路 | 预留 |

## Nav

| 文件 | 内容 |
|------|------|
| `nav/cases.py` | 精选探针 N01–N30 |
| `nav/live_default_2026_12_09.py` | 本机 `default` 会话 2026-12-09 真实用户话（L01…，与 N* 去重） |

```bash
./venv/bin/python -m core.modules.agent_legacy.evaluate.nav_probe --list
./venv/bin/python -m core.modules.agent_legacy.evaluate.nav_probe --mode regex
./venv/bin/python -m core.modules.agent_legacy.evaluate.nav_probe --batch live_2026_12_09 --mode ask --provider ntq
```
