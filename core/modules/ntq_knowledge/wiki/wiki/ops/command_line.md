---
title: 命令行怎么用
aliases:
  - cli
  - cli.py
  - 命令行
summary: 在项目根目录用 python cli.py。扫描、模拟、打标签、升级和助手都从这里进。完整清单看 -h。
---

# 命令行怎么用

在能看到 `cli.py` 的项目根目录里执行。换到子目录再跑，会找不到项目。

日常常用这几条：

- `python cli.py c`：扫描策略
- `python cli.py sim`：跑一次模拟
- `python cli.py t`：打标签。想先看看、不写入，加上 `--dry-run`
- `python cli.py a`：和助手对话
- `python cli.py v`：看版本
- `python cli.py u`：升级。正在跑的任务会被打断，详见 [怎么升级](upgrade_ntq.md)

看名单用 `python cli.py ls`。例如 `ls strategies`、`ls tags`、`ls indicators`、`ls datakeys`。

全部命令和参数：`python cli.py -h`。

扫描、模拟、打标签会占住机器。一条还没结束时，不要再开第二条去抢。

打包、检查代码用的是另一个入口 `devcli.py`，和上面这些不是同一套命令。

Windows 上，终端里的小图标会换成普通字符，这是为了不乱码。表格错位时，先把窗口拉宽。把输出存成文件后，排版可能不如窗口里整齐，文字内容还在。
