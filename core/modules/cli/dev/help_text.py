"""Dev CLI command reference (``devcli.py -h`` help text template)."""

from __future__ import annotations

DEVCLI_COMMAND_REFERENCE = """
规则:  xx=命令  -v=版本  --xx=对象参数

  python devcli.py                         先显示帮助，再显示版本（默认）  同 version / -v / --version
  python devcli.py ui                      启动 UI（launcher -d，不自动打开浏览器）
  python devcli.py uk                      结束 UI 端口（8000 + 8888）  同 ui_kill [--ntq-only]
  python devcli.py ic                      import 冒烟       同 check_import
  python devcli.py cgc                     清 .ntq           同 clear_global_cache
  python devcli.py csc                     清策略 results/   同 clear_strategy_cache
  python devcli.py dbc                     DuckDB WAL        同 db_checkpoint [--recover]
  python devcli.py ex                      导出数据包帮助    同 data_export_init（无参数只显示帮助）
  python devcli.py ex --demo|--member|--full  演示/会员/全量包  写入 userspace/.ntq/packages/{demo|member|full}
  python devcli.py pu                      打包 userspace    同 userspace_package [--no-zip]
  python devcli.py p -core_v0.3.2          发布检查          同 pack --version 0.3.2（含 ruff、模块版本不漂移）
  python devcli.py ssp 500                 分层抽样样本名单  同 sample_stock_pool N
  python devcli.py pc                      取消样本名单      同 pool_clear
  python devcli.py cd                      依赖安装风险检测  同 check_deps [--verbose]
  python devcli.py fb                      FED 前端生产构建  同 fed_build（core/ui/fed npm run build）
  python devcli.py bpe                     entity 性能基准（三档；默认 duckdb）
  python devcli.py bps                     slice 性能基准（三档；默认 duckdb）
  python devcli.py bpe --db mysql          entity + MySQL
  python devcli.py bps --db pgsql          slice + PostgreSQL
  python devcli.py bpc                     清理 BE 性能临时库 + test_strategies/*/results
  python devcli.py at "推荐一支股票"       试跑助理：意图 + 回复  同 agent_try
                                           --regex / BYOK / 本机 base_url 可随便试
                                           生产 ntq 必须加 --ntq（扣付费猫粮）

  --verbose                                开发日志（DEBUG，默认关闭）

  例: python devcli.py p -core_v0.3.2 --check-only
      同 python devcli.py pack --version 0.3.2 --check-only
      python -m core.modules.cli.dev.scripts.raw_icon_scan   # 裸状态 emoji 扫描（pack 默认会跑）
      python devcli.py bpe
      python devcli.py bps --db mysql
      python devcli.py bpe --db pgsql
      python devcli.py bpc
      python devcli.py at "推荐一支股票" --regex
      python devcli.py at "推荐一支股票" --provider deepseek
      python devcli.py at "推荐一支股票" --ntq
      # 改本机 Drupal policy：membership.json 里 base_url=http://127.0.0.1
""".strip()
