# Userspace 隔离

**一句话：`userspace/` 是「你的地盘」，`core/` 是「产品的地盘」。** 你的策略、标签、配置全放 userspace，产品升级时原样保留；core 是框架代码，升级时会被覆盖，不要往里放自己的东西。

## 目录

```
userspace/
├── strategies/              策略（运算资产）
├── extension/               core 直接消费的扩展
│   ├── tags/                标签场景
│   ├── tables/              用户表
│   ├── data_contract/       数据契约
│   ├── data_source/         用户 / 第三方数据源
│   ├── adapters/            扫描后处理适配器
│   ├── post_processors/     后处理方案
│   ├── series_relation/     序列关系场景
│   └── agent/               Agent 本机覆盖
├── modules/                 custom 模块（可关）；开关状态在 module_enabled.yaml
└── system/
    ├── config/              覆盖默认配置（含 data/、worker/、llm_providers/、membership/、prefs/）
    ├── templates/           脚手架种子
    ├── db/                  库文件；备份在 db/backup/
    ├── updater/
    └── .ntq/                运行时缓存
```

userspace 根目录按顺序找：环境变量 `NEW_TEA_QUANT_USERSPACE_ROOT` 或 `NTQ_USERSPACE_ROOT` → `.ntq/userspace-path.json` → 项目下的 `userspace/`。已配置路径即使目录尚不存在也按该路径用，不会静默改回项目内 `userspace/`。安装时用 `resolve_userspace_target` 校验可写；路径可含中文与空格。

## 配置合并

```
core/default_config/...  →  userspace/system/config/...  →  环境变量
```

`data/data.json`、`worker/worker.json`、`database/*.json` 深度合并。策略 `settings.py` 不合并。

改配置时只写要改的字段，文件名和目录要和默认配置对上。对不上就不会生效。不要改 `core` 里的默认文件，升级时会被盖掉。

## 扩展约定

| 类型 | 路径 |
| --- | --- |
| 后续处理适配器 | `userspace/extension/adapters/<name>/adapter.py` |
| 后续处理声明 | `userspace/extension/post_processors/<key>/post_processor.json` |
| 标签 | `userspace/extension/tags/<path>/` |
| 数据契约 | `userspace/extension/data_contract/<key>/` |
| 数据源 | `userspace/extension/data_source/`（官网续传：`core/modules/ntq_external/core/data_source/`） |
| LLM 供应商 | `userspace/system/config/llm_providers/` |
| Agent 覆盖 | `userspace/extension/agent/` |

自定义模块里的同类内容放在 `userspace/modules/<id>/core/<kind>/`。框架按约定发现这些目录，你不必改框架代码。

装了扩展但列表里没有时，先看目录放对了没有，类是不是按模板继承的，然后重新打开。发现发生在启动时，开着的时候改文件不会马上出现。同名的扩展可能互相挡住。

## 升级

- `core/` 换成新版本
- userspace 尽量保留；种子 / zip 按安装与升级流程合并
