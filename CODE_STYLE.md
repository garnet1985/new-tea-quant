# New Tea Quant 代码风格规范

> 最后更新：2026-11-30
> 适用范围：core/infra, core/modules
> 给 agent / 人写代码用：错误与类型以本节现网约定为准，勿另造全库异常树或未启用的类型检查器政策。

---

## 目录

- [1. 命名规范](#1-命名规范)
- [2. 架构层次设计](#2-架构层次设计)
- [3. 代码组织](#3-代码组织)
- [4. 类的设计原则](#4-类的设计原则)
- [5. API 设计规范](#5-api-设计规范)
  - [5.5 类型注解（公开面）](#55-类型注解公开面)
  - [5.6 返回值与失败形态](#56-返回值与失败形态)
- [6. API 契约规范](#6-api-契约规范)
- [7. 错误处理](#7-错误处理)
  - [7.1 分层约定](#71-分层约定)
  - [7.2 异常怎么选、怎么抛](#72-异常怎么选怎么抛)
  - [7.3 日志通道](#73-日志通道)
  - [7.4 错误日志规范](#74-错误日志规范)
- [8. 测试规范](#8-测试规范)
  - [8.4 TEST_CASES.md 测试索引](#84-test_casesmd-测试索引)
- [9. 文档规范](#9-文档规范)
- [10. 导入规范](#10-导入规范)
- [11. 版本管理规范](#11-版本管理规范)
- [12. 注释规范](#12-注释规范)
- [13. 定期代码清理](#13-定期代码清理)

---

## 1. 命名规范

### 1.1 基本原则

- **清晰优于简洁**：函数名和变量名应该自解释
- **一致优于个性**：整个项目保持统一的命名风格；同一上下文里同一事物只用一个英文名
- **标识符用英文**：变量、函数、类、模块、文件名用英文
- **注释和文档用中文**：模块 / 类 / 函数 docstring、行内注释、Markdown 用中文（面向用户的提示信息同样用中文）

### 1.2 变量命名

| 类型 | 规范 | 示例 | 说明 |
|------|------|------|------|
| 普通变量 | snake_case | `user_name`, `stock_count` | 小写+下划线 |
| 常量 | UPPER_SNAKE_CASE | `MAX_RETRY_COUNT`, `DEFAULT_TIMEOUT` | 全大写+下划线 |
| 类名 | PascalCase | `CalendarService`, `DatabaseManager` | 每个单词首字母大写 |
| 模块/包名 | snake_case | `data_manager`, `calendar_service` | 小写+下划线 |
| 私有属性/方法 | _snake_case | `_internal_cache`, `_validate_input()` | 单下划线前缀 |
| 保护属性/方法 | __snake_case | `__secret_key` | 双下划线前缀（避免使用，Python名称修饰会导致问题） |

### 1.3 模块命名和暴露规范

**模块命名规范：**

| 文件类型 | 命名规范 | 示例 | 说明 |
|---------|---------|------|------|
| 模块主文件 | 模块名.py | `discovery.py`, `project_context.py` | 对外暴露API |
| 内部实现文件夹 | `core/` | `core/file_manager.py`, `core/config_manager.py` | 不要使用 `_impl/`, `modules/` |
| 根目录文件 | 只保留必需文件 | `discovery.py`, `api.yaml`, `module_info.yaml`, `glossary.yaml`, `__init__.py` | 不保留冗余文件 |

**API命名规范：**

| 命名方式 | 规范 | 示例 | 说明 |
|---------|------|------|------|
| namespace API | 使用嵌套结构 | `Discovery.file.xxx`, `ProjectContext.path.xxx` | 提供namespace分组 |
| Facade类命名 | 简洁直观 | `Discovery`, `ProjectContext` | 单一对外入口 |
| 不暴露内部class | 不导出实现类 | 不暴露 `FileUtils`, `ConfigManager` | 保持内部私有 |
| 不暴露便捷函数 | 不导出便捷方法 | 不暴露 `find_file`, `load_json` | 使用namespace API代替 |

**示例：**
```python
# ✅ 推荐：模块命名和暴露方式
discovery/
├── discovery.py          # 模块主文件（对外API）
├── core/                 # 内部实现目录（不要用_impl/）
│   ├── file_manager.py
│   └── config_manager.py
├── api.yaml
├── module_info.yaml
├── glossary.yaml
└── __init__.py          # 只导出 Discovery

# __init__.py
from .discovery import Discovery

__all__ = ['Discovery']  # 只导出Facade类

# 使用示例
from discovery import Discovery

file_path = Discovery.file.find_file("config.yaml")  # namespace API
project_root = Discovery.path.get_root()

# ❌ 禁止：错误的命名和暴露
discovery/
├── _impl/               # ❌ 不要用 _impl/
├── modules/             # ❌ 不要用 modules/
├── file_utils.py        # ❌ 不要暴露内部实现
└── __init__.py
    # ❌ 导出内部类
    from .file_utils import FileUtils
    from .config_manager import ConfigManager

    # ❌ 导出便捷函数
    def find_file(filename):
        return FileUtils.find_file(filename)

    __all__ = ['Discovery', 'FileUtils', 'ConfigManager', 'find_file']
```

### 1.3 函数命名规范

#### 1.3.1 数据转换/组装/解析

```python
# 数据格式转换（to_xxx）
def to_dict(obj) -> dict:
    """转换为字典"""
    pass

def to_dataframe(data) -> pd.DataFrame:
    """转换为DataFrame"""
    pass

# 数据解析（from_xxx，与to_xxx对应）
def from_dict(data: dict) -> BacktestConfig:
    """从字典解析为配置对象"""
    pass

def from_json_string(json_str: str) -> dict:
    """从JSON字符串解析为字典"""
    pass

# 复杂格式/类解析（parse_xxx）
def parse_config_file(path: str) -> dict:
    """解析配置文件（处理文件读取、格式验证等）"""
    pass

def parse_database_url(url: str) -> DatabaseConfig:
    """解析数据库URL为配置对象"""
    pass

def parse_backtest_result(raw_data: bytes) -> BacktestResult:
    """解析回测结果数据（处理反序列化、字段映射等）"""
    pass

# 数据组装（构建复杂对象）
def build_query_params(filters: dict) -> dict:
    """组装查询参数"""
    pass

def assemble_report_data(raw_data: dict) -> ReportData:
    """组装报表数据"""
    pass
```

**命名规范对比：**
| 场景 | 前缀 | 示例 | 说明 |
|------|------|------|------|
| 格式转换 | `to_xxx` | `to_dict()` | 简单的格式转换 |
| 格式解析 | `from_xxx` | `from_dict()` | 简单的反向转换，与`to_xxx`对应 |
| 复杂解析 | `parse_xxx` | `parse_config_file()` | 复杂格式、多步骤解析、涉及验证和映射 |
| 数据组装 | `build_xxx` / `assemble_xxx` | `build_query_params()` | 从多个数据源组装复杂对象 |

#### 1.3.2 数据/逻辑验证
```python
# 布尔验证（返回 True/False）
def is_valid_stock_id(stock_id: str) -> bool:
    """验证股票ID格式是否有效"""
    pass

def is_trading_day(date: str) -> bool:
    """判断是否为交易日"""
    pass

# 抛异常验证（验证失败抛出异常）
def validate_config(config: dict) -> None:
    """验证配置，失败抛出 ValueError"""
    pass

def validate_schema(data: dict, schema: dict) -> None:
    """验证数据结构，失败抛出 ValueError"""
    pass
```

#### 1.3.3 数据获取
```python
# 从外部API请求
def fetch_stock_price(stock_id: str) -> float:
    """从第三方API获取股价"""
    pass

def send_request_to_exchange(params: dict) -> dict:
    """发送请求到交易所"""
    pass

# 从数据库/文件加载
def load_trade_calendar() -> List[str]:
    """从数据库加载交易日历"""
    pass

def save_backtest_result(result: dict) -> None:
    """保存回测结果到数据库"""
    pass

# 从内存/缓存获取
def get_latest_price(stock_id: str) -> float:
    """从缓存获取最新价格"""
    pass

def set_config(key: str, value: Any) -> None:
    """设置配置"""
    pass
```

#### 1.3.4 异步操作
```python
# 异步操作统一后缀 _async
async def fetch_data_async(url: str) -> dict:
    """异步获取数据"""
    pass

async def save_result_async(data: dict) -> None:
    """异步保存结果"""
    pass
```

#### 1.3.5 逻辑分支（复杂条件判断）
```python
# 简单逻辑：直接在代码中判断
if stock_id.startswith('6'):
    # 处理上交所股票

# 复杂逻辑：提取为函数
def is_shanghai_stock(stock_id: str) -> bool:
    """判断是否为上交所股票（6开头）"""
    return stock_id.startswith('6')

def is_valid_backtest_period(start_date: str, end_date: str) -> bool:
    """验证回测区间是否有效（起止日期合法且区间内有交易日）"""
    pass

# 使用
if is_shanghai_stock(stock_id):
    # 处理上交所股票
```

---

## 2. 架构层次设计

### 2.1 编排层 vs 实施层

项目采用**双层次架构设计**，明确区分流程控制和具体实现：

#### 编排层（Orchestration Layer）

**角色类比：车间经理**

- **职责**：流程管控、资源协调、异常处理
- **关注点**：可读性、业务逻辑清晰度
- **调试场景**：业务流程错误、状态不一致、资源调度问题
- **命名特征**：`run_xxx`, `execute_xxx`, `process_xxx`, `flow_xxx`

```python
class BacktestOrchestrator:
    """
    回测编排器 - 管理整个回测流程
    
    职责：
        - 协调数据加载、策略执行、结果分析等步骤
        - 处理异常和状态转换
        - 记录流程日志
    
    不负责：
        - 具体的数据加载算法
        - 策略的具体计算逻辑
    """
    
    def run_backtest(self, strategy_name: str) -> BacktestResult:
        """编排完整的回测流程"""
        # 1. 加载配置
        config = self._load_config(strategy_name)
        
        # 2. 加载历史数据（调用实施层）
        data_loader = DataLoader(config)
        historical_data = data_loader.load_data()
        
        # 3. 执行回测（调用实施层）
        engine = BacktestEngine(config)
        result = engine.execute(historical_data)
        
        # 4. 分析结果（调用实施层）
        analyzer = ResultAnalyzer()
        report = analyzer.generate_report(result)
        
        return report
```

#### 实施层（Implementation Layer）

**角色类比：工人**

- **职责**：具体计算、数据处理、算法实现
- **关注点**：计算准确性、算法效率、单元测试覆盖
- **调试场景**：算法错误、计算精度问题、性能瓶颈
- **命名特征**：具体功能命名，如 `calculate_xxx`, `filter_xxx`, `normalize_xxx`

```python
class BacktestEngine:
    """
    回测引擎 - 具体执行策略回测
    
    职责：
        - 应用策略逻辑计算买卖信号
        - 计算持仓、收益、风险指标
        - 处理具体的数值计算
    
    不负责：
        - 数据加载流程
        - 结果展示和分析
    """
    
    def execute(self, historical_data: pd.DataFrame) -> dict:
        """执行回测计算（纯计算逻辑）"""
        # 具体的计算实现
        signals = self._calculate_signals(historical_data)
        positions = self._simulate_positions(signals)
        returns = self._calculate_returns(positions)
        
        return {
            'signals': signals,
            'positions': positions,
            'returns': returns
        }
    
    def _calculate_signals(self, data: pd.DataFrame) -> np.ndarray:
        """计算交易信号（具体算法）"""
        # 纯数学计算，便于单元测试
        pass
```

### 2.2 层次划分原则

| 判断维度 | 编排层 | 实施层 |
|---------|--------|--------|
| **代码行数** | 通常10-50行，调用多个实施层 | 可较长，专注单一计算 |
| **函数调用** | 调用多个实施层方法 | 不调用编排层，可调用其他实施层 |
| **返回值** | 通常返回复杂对象/结果 | 返回具体计算结果 |
| **异常处理** | 捕获并转换异常 | 抛出具体异常 |
| **日志** | 记录流程节点 | 记录计算细节（可选） |
| **测试重点** | 集成测试、流程测试 | 单元测试、算法验证 |

### 2.3 代码示例对比

**错误的设计（混合编排和实施）：**

```python
# ❌ 不推荐：编排层包含具体计算逻辑
class BacktestManager:
    def run_backtest(self, strategy_name: str):
        config = self._load_config(strategy_name)
        
        # 具体数据加载逻辑混在编排流程中
        db = DatabaseManager()
        query = f"SELECT * FROM stock_kline WHERE stock_id IN ({stock_ids})"
        data = pd.read_sql(query, db.engine)
        
        # 具体计算逻辑混在编排流程中
        signals = []
        for date in data['date'].unique():
            day_data = data[data['date'] == date]
            signal = self._calculate_signal(day_data)  # 具体算法
            signals.append(signal)
        
        # 流程继续...
```

**正确的设计（清晰分层）：**

```python
# ✅ 推荐：编排层专注流程
class BacktestOrchestrator:
    def run_backtest(self, strategy_name: str):
        config = self._load_config(strategy_name)
        
        # 调用实施层：数据加载
        loader = DataLoader(config)
        data = loader.load_historical_data()
        
        # 调用实施层：策略执行
        engine = BacktestEngine(config)
        result = engine.execute(data)
        
        # 调用实施层：结果分析
        analyzer = ResultAnalyzer()
        report = analyzer.analyze(result)
        
        return report

# ✅ 推荐：实施层专注计算
class DataLoader:
    def load_historical_data(self) -> pd.DataFrame:
        """具体的数据加载实现"""
        db = DatabaseManager()
        query = self._build_query(self.config.stock_ids)
        return pd.read_sql(query, db.engine)

class BacktestEngine:
    def execute(self, data: pd.DataFrame) -> dict:
        """具体的回测计算"""
        signals = self._calculate_all_signals(data)
        return self._simulate_trading(signals)
```

### 2.4 模块文件组织

```
module_name/
├── orchestrator.py        # 编排层（流程管理）
├── loader.py              # 实施层（数据加载）
├── engine.py              # 实施层（核心计算）
├── analyzer.py            # 实施层（结果分析）
└── utils.py               # 实施层（辅助计算）
```

**命名约定：**
- 编排层文件：`orchestrator.py`, `manager.py`, `coordinator.py`, `flow.py`
- 实施层文件：`engine.py`, `loader.py`, `analyzer.py`, `calculator.py`, `processor.py`

---

## 3. 代码组织

### 3.1 模块结构

每个模块应遵循以下标准结构：

```
module_name/
├── __test__/              # 单元测试（必须）
│   ├── __init__.py
│   ├── test_xxx.py
│   └── test_yyy.py
├── docs/                  # 文档（推荐；清单见 docs/module-doc-standard.md）
│   ├── ARCHITECTURE.md
│   ├── DECISIONS.md
│   └── CONCEPTS.md
├── sub_module_1/          # 子模块
│   ├── __init__.py
│   └── ...
├── __init__.py            # 模块初始化
├── main_file.py           # 主要业务代码
├── helper.py              # 辅助函数
├── constants.py           # 常量定义
├── types.py               # 类型定义
└── README.md              # 模块说明
```

### 3.2 文件职责划分

| 文件名 | 职责 | 示例内容 |
|--------|------|----------|
| `service.py` | 业务服务类 | `CalendarService`, `StockService` |
| `manager.py` | 管理器类 | `DatabaseManager`, `ConfigManager` |
| `utils.py` / `helpers.py` | 工具函数 | `Utils.deep_merge()`, `format_date()` |
| `constants.py` | 常量定义 | `MAX_RETRY = 3`, `DEFAULT_TIMEOUT = 30` |
| `types.py` | 类型定义（少用；优先模块根 `contracts.py`） | `TypedDict`, `NamedTuple` |
| `models.py` | 数据模型 | `@dataclass` |
| `contracts.py` | 跨模块契约（类型 + 领域异常） | `@dataclass`, `Enum`, `class FooError(ValueError)` |

### 3.3 导入顺序

```python
# 1. 标准库
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar  # 新建优先内置泛型：list/dict/tuple、X | None

# 2. 第三方库
import numpy as np
import pandas as pd

# 3. 本项目内部模块（绝对导入）
from core.infra.db.contracts import DatabaseManager
from core.infra.utils.utils import Utils

# 4. 相对导入（仅在包内部使用）
from .constants import MAX_RETRY
from .types import BacktestResult
```

**规则：**
- 每组导入之间空一行
- 组内按字母顺序排列
- 优先使用绝对导入
- 避免使用 `from xxx import *`

---

## 4. 类的设计原则

### 4.1 类的选择指南

| 场景 | 推荐方式 | 示例 | 说明 |
|------|---------|------|------|
| **业务服务** | 实例类 + 依赖注入 | `CalendarService(data_manager)` | 有状态，需要依赖 |
| **管理器/协调器** | 单例（谨慎使用） | `DatabaseManager` | 全局唯一，生命周期等同于进程 |
| **工具函数集合** | 静态方法类 | `Utils.deep_merge()` | 无状态，逻辑分组 |
| **数据模型** | `@dataclass` 或 Pydantic | `BacktestConfig` | 纯数据容器 |
| **抽象基类** | ABC + `@abstractmethod` | `BaseLoader` | 定义接口规范 |

### 4.2 类的文档模板

类 docstring 一句话说明职责；只有非显而易见的约束才补充一句。

```python
class CalendarService:
    """交易日历查询与缓存。"""

    def __init__(self, data_manager: DataManager):
        super().__init__(data_manager)
        self._trade_calendar = data_manager.get_table("sys_data_trade_calendar")

    def get_latest_completed_trading_date(self) -> str:
        """返回最新已完成交易日（YYYYMMDD）。"""
        pass
```

**不写：** 使用示例、`Args`/`Returns` 复述签名、方法列表（对外 API 见 `api.yaml` / `OVERVIEW.md`）。

### 4.3 类的构造方式

#### 3.3.1 依赖注入（推荐）
```python
class StockService:
    def __init__(self, data_manager: DataManager, cache: Cache):
        self._data_manager = data_manager
        self._cache = cache
```

**优点：**
- 易于测试（可注入mock）
- 生命周期由调用方管理
- 依赖关系显式

#### 3.3.2 全局单例（谨慎使用）
```python
class DatabaseManager:
    _instance = None

    @classmethod
    def get_default(cls) -> "DatabaseManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
```

**适用场景：**
- 数据库连接池
- 配置管理器
- 日志管理器

**注意：** 单例常驻内存，仅在真正需要全局状态时使用。

---

## 5. API 设计规范

### 5.1 Facade模式要求

**核心原则：**
- **只暴露一个Facade类**：模块对外只提供一个主要类作为入口
- **不暴露内部实现**：内部Manager、Utils、Helper类不对外导出
- **不暴露便捷函数**：不提供平铺的便捷方法，使用namespace API代替

**示例：**
```python
# ✅ 推荐：Facade模式
class Discovery:
    """
    项目发现服务 - Facade类

    对外唯一入口，提供namespace API
    """

    def __init__(self):
        self._file_manager = FileManager()      # 内部实现，不对外暴露
        self._config_manager = ConfigManager()  # 内部实现，不对外暴露

    @property
    def file(self) -> FileNamespace:
        """文件相关API namespace"""
        return FileNamespace(self._file_manager)

    @property
    def path(self) -> PathNamespace:
        """路径相关API namespace"""
        return PathNamespace(self._file_manager)

# __init__.py
from .discovery import Discovery

__all__ = ['Discovery']  # 只导出Facade类

# ❌ 禁止：暴露多个类和便捷函数
class FileUtils:  # ❌ 不应该对外暴露
    """内部实现类"""
    pass

class ConfigManager:  # ❌ 不应该对外暴露
    """内部实现类"""
    pass

def find_file(filename):  # ❌ 不应该暴露便捷函数
    """便捷函数"""
    return FileUtils.find_file(filename)

__all__ = ['Discovery', 'FileUtils', 'ConfigManager', 'find_file']
```

### 5.2 Namespace API设计

**namespace分组原则：**
- **功能分组**：按功能域分组（如 file, path, config）
- **嵌套结构**：使用property提供namespace入口
- **命名清晰**：namespace名称直观表达功能域

**示例：**
```python
# ✅ 推荐：namespace API设计
class Discovery:
    """Facade类"""

    @property
    def file(self) -> FileNamespace:
        """文件相关操作"""
        return FileNamespace(self._file_manager)

    @property
    def path(self) -> PathNamespace:
        """路径相关操作"""
        return PathNamespace(self._file_manager)

class FileNamespace:
    """文件namespace"""

    def find_file(self, filename: str) -> Path:
        """查找文件"""
        return self._manager.find_file(filename)

    def load_json(self, path: Path) -> dict:
        """加载JSON文件"""
        return self._manager.load_json(path)

# 使用示例
from discovery import Discovery

# 使用namespace API
file_path = Discovery.file.find_file("config.yaml")  # 清晰的namespace结构
config = Discovery.file.load_json(file_path)
project_root = Discovery.path.get_root()

# ❌ 禁止：平铺API
class Discovery:
    def find_file(self, filename):  # ❌ 不使用平铺API
        pass

    def load_json(self, path):      # ❌ 不使用平铺API
        pass

# 使用平铺API（混乱）
file_path = Discovery().find_file("config.yaml")  # ❌ 不直观
config = Discovery().load_json(file_path)
```

### 5.3 不保留向后兼容proxy

**原则：**
- **0.x版本直接改动**：开发阶段允许颠覆性改动
- **不保留旧API proxy**：不提供向后兼容的代理函数
- **不保留类名alias**：不使用alias保留旧类名

**示例：**
```python
# ✅ 推荐：0.x版本直接改动
# 旧版本 0.3.0
# find_file("config.yaml")  # 平铺API

# 新版本 0.4.0
# Discovery.file.find_file("config.yaml")  # namespace API

# 直接删除旧API，不保留proxy
__all__ = ['Discovery']  # 只导出新API

# ❌ 禁止：保留向后兼容proxy
def find_file(*args, **kwargs):
    """已废弃，请使用 Discovery.file.find_file"""
    warnings.warn("find_file is deprecated, use Discovery.file.find_file")
    return Discovery.file.find_file(*args, **kwargs)

# ❌ 禁止：保留旧类名alias
FileUtils = Discovery  # 不允许alias
ConfigFinder = Discovery  # 不允许alias
```

### 5.4 函数签名规范

```python
def fetch_stock_data(
    stock_id: str,
    start_date: str,
    end_date: str,
    *,
    include_adjusted: bool = True,
    cache_enabled: bool = False,
) -> pd.DataFrame:
    """按日期区间拉取股票 K 线（含可选复权）。"""
    pass
```

**规范要点：**
- 必选参数在前，可选参数在后
- 必选参数后加 `*,` 强制使用关键字参数
- 类型注解必须完整（见 5.5）
- docstring 说明「做什么」；签名和类型已表达的信息不必重复

### 5.5 类型注解（公开面）

公开 Facade / `contracts` 方法：**参数与返回值都要有注解**。本仓库暂不上 mypy/pyright；以注解完整 + `pyproject.toml` 里已开的 ruff 正确性规则为准（含 RUF012 / RUF013）。

| 约定 | 说明 |
|------|------|
| 新建代码 | 优先 `list` / `dict` / `tuple`、`X \| None`；默认值 `None` 时注解必须含 `None`（RUF013） |
| 旧代码 | 不强制全量 `Optional`→`\| None`、`Dict`→`dict`（与 ruff 未开 UP 一致）；**同一文件内不要混两套拼写** |
| 结构 | 稳定结构用 `@dataclass` / `TypedDict` 放 `contracts`；少用 `Dict[str, Any]` 当长期契约 |
| 类属性 | 有意共享的可变类属性标 `ClassVar[...]`（RUF012）；实例可变默认仍走 B006 / `default_factory` |
| `Any` | 仅用于真正异构的 payload / 透传；新 API 能收窄就收窄 |

```python
# ✅ 新建
def get_sim_max() -> int | None: ...

# ✅ 类级共享表
class Registry:
    _items: ClassVar[dict[str, object]] = {}

# ❌ 隐式 Optional（RUF013）
def bad(x: int = None) -> int: ...
```

### 5.6 返回值与失败形态

#### 5.6.1 单一 / 多个数据
```python
def get_stock_name(stock_id: str) -> str:
    """返回股票名称。"""
    return "平安银行"


class StockInfo(TypedDict):
    stock_id: str
    name: str
    industry: str


def get_stock_info(stock_id: str) -> StockInfo:
    ...
```

优先 `TypedDict` / dataclass，而不是无文档的 `dict[str, Any]`。

#### 5.6.2 可能失败的操作（与第 7 节一致）

| 场景 | 做法 |
|------|------|
| Facade / 库内业务失败 | **raise**（默认） |
| 「没有」是正常结果（查找未命中） | 返回 `None`，注解含 `None` |
| HTTP / BFF 适配 | 可用 `(data, err[, status])`；**仅限 BFF**，core 不要推广 |
| 需要结构化成败 | 模块 `contracts` 里的 dataclass / 命名结果类型；不要发明全库统一的 `FetchResult` |

```python
# ✅ Facade：失败 raise
def fetch_data(url: str) -> dict:
    if not url:
        raise ValueError("URL 不能为空")
    return requests.get(url).json()

# ✅ 查找未命中
def find_stock(stock_id: str) -> Stock | None:
    ...

# ✅ BFF 边界（不要拷到 core Facade）
def bff_load(...) -> tuple[dict | None, str | None, int]:
    ...
```

---

## 6. API 契约规范

### 6.1 API契约文件定义

每个模块必须在根目录包含 `api.yaml`，定义所有公开API：

**文件结构：**
```
module_name/
├── module_info.yaml      # 模块元数据（名称、版本、依赖）
├── api.yaml              # API契约定义（签名、参数、返回值、异常）
├── api_test/             # API测试目录（优先级高于UT）
├── __test__/             # 单元测试目录
└── docs/
    └── API.md            # 详细文档（使用说明、最佳实践）
```

**职责分离：**
- `module_info.yaml`：模块元数据（name, version, dependencies）
- `api.yaml`：API契约（签名、参数、返回值、异常、测试要求）
- `docs/API.md`：详细文档（使用说明、最佳实践、示例）

### 6.2 api.yaml 文件格式

```yaml
# API Contract - infra.project_context
# Version: 0.3.1
# Last Updated: 2026-06-26
#
# 目的：
#   - 为所有API建立快捷目录
#   - 让开发者和自动测试一目了然
#   - 用户知道有哪些API和怎么用
#   - 测试知道有哪些对外接口和用法，快速覆盖

module: infra.project_context
version: 0.3.1

---

ProjectContextManager:
  layer: orchestrator
  description: "Facade，组合各Manager提供统一入口"

  apis:
    core_info():
      description: "获取 core meta 信息"
      stability: stable
      binding: instance
      parameters:
        - "无参数"
      returns: Optional[Dict[str, Any]]
      throws: []
      example: |
        ctx = ProjectContextManager()
        info = ctx.core_info()
        # {"version": "0.4.1", "release_date": "2026-06-26"}

    core_version():
      description: "获取 core 版本号"
      stability: stable
      binding: instance
      parameters:
        - "无参数"
      returns: Optional[str]
      throws: []
      example: |
        ctx = ProjectContextManager()
        version = ctx.core_version()  # "0.4.1"

---

PathManager:
  layer: implementation
  description: "路径管理器 - 提供项目常用路径的快捷访问"

  apis:
    get_root():
      description: "获取项目根目录的绝对路径"
      stability: stable
      binding: static
      parameters:
        - "无参数"
      returns: Path
      throws: []
      example: |
        root = PathManager.get_root()  # /path/to/new-tea-quant

---

# API稳定性分级定义
api_stability_levels:
  stable:
    description: "API稳定，不会轻易修改"
    breaking_change_risk: low

  beta:
    description: "API可能调整，但会提前通知"
    breaking_change_risk: medium

  experimental:
    description: "API可能随时修改，仅供实验"
    breaking_change_risk: high

  deprecated:
    description: "API已废弃，将在未来版本删除"
    breaking_change_risk: high
```

### 6.3 API定义字段说明

**核心字段（每个API必须包含）：**

| 字段 | 类型 | 说明 | 是否必需 |
|------|------|------|---------|
| `description` | string | API功能描述 | ✅ 必需 |
| `stability` | enum | API稳定性级别（stable/beta/experimental/deprecated） | ✅ 必需 |
| `binding` | enum | 方法绑定方式：`static` / `class` / `instance` | ✅ 必需 |
| `parameters` | list | 参数列表（带注释） | ✅ 必需 |
| `returns` | type | 返回值类型（带注释） | ✅ 必需 |
| `throws` | list | 异常列表 | ✅ 必需 |
| `example` | string | 使用示例 | ✅ 必需 |

**binding 取值说明：**

| 值 | 含义 | 典型用法 |
|----|------|---------|
| `static` | 静态方法或类命名空间函数 | `@staticmethod`、`Class.method()` |
| `class` | 类方法 | `@classmethod` |
| `instance` | 实例方法 | `self.method()` |

> 历史字段 `is_static` 已废弃，请改用 `binding`。迁移：`is_static: true` → `binding: static`；`is_static: false` → `binding: instance`（若为 `@classmethod` 则用 `class`）。

**可选字段（根据需要添加）：**

| 字段 | 类型 | 说明 | 使用场景 |
|------|------|------|---------|
| `environment_dependencies` | list | 环境变量依赖 | 有环境变量依赖时添加 |

**类级别字段：**

| 字段 | 类型 | 说明 | 是否必需 |
|------|------|------|---------|
| `layer` | enum | 层次（orchestrator/implementation） | ✅ 必需 |
| `description` | string | 类描述 | ✅ 必需 |

### 6.4 参数格式定义

**无参数：**
```yaml
parameters:
  - "无参数"
```

**有参数：**
```yaml
parameters:
  - default_path: Path  # 默认配置文件路径
  - user_path: Path  # 用户配置文件路径（可选）
  - deep_merge_fields: Optional[Set[str]] = None  # 深度合并字段
```

**参数格式规范：**
- 格式：`name: type = default_value  # comment`
- 默认值：可选参数必须标注默认值（`= None`, `= "json"`）
- 注释：每个参数必须添加简短注释

### 6.5 异常格式定义

**无异常：**
```yaml
throws: []
```

**有异常：**
```yaml
throws:
  - type: ValueError
    condition: "domain包含非法路径（如'..')"
  - type: OverridableConfigNotFoundError
    condition: "core和userspace均未找到配置"
```

### 6.6 API稳定性分级

| 级别 | 描述 | 使用场景 | Breaking Change风险 |
|------|------|---------|-------------------|
| `stable` | API稳定，不会轻易修改 | 已验证的核心API | 低 |
| `beta` | API可能调整，但会提前通知 | 新功能测试阶段 | 中 |
| `experimental` | API可能随时修改，仅供实验 | 实验性功能 | 高 |
| `deprecated` | API已废弃，将在未来版本删除 | 旧API，保留向后兼容 | 高 |

### 6.7 API测试覆盖要求

**测试优先级：**
```
API测试 > UT测试
```

**API测试必须覆盖：**
1. API签名正确性
2. 参数验证（正常、边界、非法）
3. 返回值类型和格式
4. 异常处理（预期异常、未预期异常）
5. 使用示例验证

**测试目录结构：**
```
module_name/
├── api_test/                    # API测试（优先级高于UT）
│   ├── __init__.py
│   ├── test_api_class1.py
│   ├── test_api_class2.py
│   └── api_test_runner.py      # 基于api.yaml自动生成测试
├── __test__/                    # 单元测试
│   ├── test_class1.py
│   └── test_class2.py
```

---

## 7. 错误处理

**原则：** 分层一致，不建全库根异常树。文档示例必须能在仓库里找到对应类型；禁止只写在规范里、代码里不存在的 `NewTeaQuantError` 一类基类。

### 7.1 分层约定

| 层 | 失败怎么表达 | 说明 |
|----|--------------|------|
| Facade / `contracts` / 库内服务 | **raise** | 公开入口在模块根 `API.md` 写清「错误与异常」 |
| 模块领域错误 | 放在该模块 **`contracts.py`**（或极少数已有的邻近契约文件） | 如 `AiError`、`AgentError`、`JobRunningBusyError`；薄包装即可，常继承 `ValueError` / `RuntimeError` / `Exception` |
| BFF / HTTP | `(data, err[, status])` 或框架响应 | 适配层专用；**不要**当成 core 通用返回约定 |
| CLI 命令入口 | 捕获后 `print` 结论 + 适当 exit；意外失败再 `logger.exception` | 见 7.3 |

### 7.2 异常怎么选、怎么抛

1. **参数 / 状态不合法**：默认 `ValueError` / `TypeError`，消息带上下文。
2. **调用方需要按类型分支**（重试、HTTP 映射、CLI 分行处理）：再在模块 `contracts` 定义领域异常；不要为「好看」每个模块都套一层。
3. **`except` 里再 raise**：必须 `raise ... from e` 或故意切断时用 `from None`（B904）。
4. **`except Exception`**：只放在进程 / 请求 / 作业边界（CLI main、BFF 路由、worker 顶层）；库内优先具体异常。
5. **禁止**：裸 `except:`；全库统一 `exceptions.py` 基类树；在 core Facade 上推广 `(None, err)` 元组返回。

```python
# ✅ 默认：内置异常 + 上下文
def validate_stock_id(stock_id: str) -> None:
    if not stock_id:
        raise ValueError("股票代码不能为空")
    if not stock_id.endswith((".SZ", ".SH")):
        raise ValueError(f"无效的股票代码格式: {stock_id}")

# ✅ 需要分支时：模块 contracts 里的领域异常
def load_settings(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise OverridableConfigNotFoundError(f"配置不存在: {path}") from e
    except json.JSONDecodeError as e:
        raise ValueError(f"配置不是合法 JSON: {path}") from e

# ✅ 边界宽捕
try:
    return run_job()
except JobRunningBusyError as e:
    return None, str(e), 409
except Exception as e:
    logger.exception("job failed")
    return None, str(e) or "执行失败", 502
```

### 7.3 日志通道

两套输出，读者不同：

| 通道 | 读者 | 放哪里 |
|------|------|--------|
| `print` | 正在看这个终端的人 | `cli` / `devcli` 的命令结果、进度、预期内的失败 |
| `logger` | 看日志排障的开发者 | 引擎、服务、BFF、worker、数据层 |

`devcli` 的操作者也是开发者，但命令打出来的仍是这条命令的结果，用 `print`。内部诊断用 `logger`。

网页用户看的是接口返回和界面，不看 stdout。BFF 只使用 `logger`。

**命令行级别**（`core/modules/cli/shared/logging_setup.py` 的 `setup_cli_logging`，`cli` 与 `devcli` 共用）：

- 默认 `WARNING`：终端上只有 `print` 的命令结果，以及真正的警告和错误。
- `--verbose`：`DEBUG`，开发诊断才出现。
- 操作者必须看到的句子用 `print`，不要只写 `logger.info`。默认级别下 `INFO` 不会出现在终端。
- 同一句不要再 `logger.warning` / `logger.error` 打一遍，否则终端上会有一条干净输出，再加一条带时间戳的日志。
- 需要在 `--verbose` 里留底时，另外写 `logger.info` / `logger.debug`。
- 意外失败：`print` 一句能采取行动的结论，`logger.exception` 记栈。

```python
# 命令结果
print(f"已导出: {out.resolve()}", flush=True)

# 预期内的失败（用户能处理）
print(f"策略不存在: {spec}", flush=True)

# 意外失败：用户看结论，开发者看栈
print(f"执行失败: {exc}", flush=True)
logger.exception("执行失败")
```

**库代码**（引擎、服务、数据层）用模块级 logger，不用 `print`：

```python
import logging

logger = logging.getLogger(__name__)

logger.info("执行数据源 [%s/%s]: %s", idx + 1, total, key)
logger.warning("数据验证失败: %s", exc)
logger.error("处理数据失败: %s", exc, exc_info=True)
```

`logger` 用 `%s` 占位，不要用 f-string，未输出的级别不必先格式化。报告展示、回测进度、探针等待这类专门写给终端的进度，可以 `print`；调度细节、合约加载、共享内存、缓存未命中留在 `logger`。

### 7.4 错误日志规范

库代码里的失败记到 `logger`，再把异常抛出去。命令入口另按 7.3 给操作者 `print` 一句结论。

```python
import logging

logger = logging.getLogger(__name__)

def process_data(data: dict) -> None:
    try:
        validate_data(data)
        save_data(data)
    except ValueError as e:
        logger.warning("数据验证失败: %s", e)
        raise
    except Exception:
        logger.exception("处理数据失败")
        raise
```

---

## 8. 测试规范

### 8.1 测试文件组织

```
module_name/
├── __test__/
│   ├── __init__.py
│   ├── test_service.py          # 测试 service.py
│   ├── test_manager.py           # 测试 manager.py
│   ├── test_integration.py      # 集成测试
│   └── test_fixtures.py         # 测试固件
```

### 8.2 测试命名规范

```python
# 测试文件：test_calendar_service.py
import pytest
from core.modules.data_manager import DataManager

class TestCalendarService:
    """日历服务测试（经 DataManager.calendar；实现测可 deep-import）"""

    def test_get_latest_trading_date_success(self):
        """测试获取最新交易日 - 成功场景"""
        pass

    def test_get_latest_trading_date_empty_calendar(self):
        """测试获取最新交易日 - 日历为空"""
        pass

    def test_is_trading_day_with_valid_date(self):
        """测试判断交易日 - 有效日期"""
        pass

    def test_is_trading_day_with_weekend(self):
        """测试判断交易日 - 周末"""
        pass

    def test_is_trading_day_with_invalid_format(self):
        """测试判断交易日 - 日期格式错误"""
        with pytest.raises(ValueError):
            self.service.is_trading_day("2024-01-01")
```

### 8.3 测试覆盖要求

- **单元测试**：覆盖所有公开方法
- **边界测试**：测试边界条件（空值、极值、非法值）
- **异常测试**：测试所有异常分支
- **集成测试**：测试模块间交互（业务模块 `__test__`；核心模块保持纯单元测试）

### 8.4 TEST_CASES.md 测试索引

核心模块在每个 `__test__/` 维护一份 `TEST_CASES.md`（**取代**已废弃的 `test_cases.yaml`），并与 pytest 对齐。

| 用途 | 去哪 |
|------|------|
| 结构 / 章节 / 规则（文档 SSOT） | [`docs/module-doc-standard.md`](docs/module-doc-standard.md) §4 |
| 可 copy 骨架 | [`docs/doc_templates/module/__test__/TEST_CASES.md`](docs/doc_templates/module/__test__/TEST_CASES.md) |
| 测试目录职责（api / 包内 unit / `__performance__`） | [`CORE_MODULE_STANDARDS.md`](CORE_MODULE_STANDARDS.md) 指标 2、14 |
| 模板总览 | [`docs/doc_templates/README.md`](docs/doc_templates/README.md) |

**规则（摘要，细则以文档规范为准）：**
- Case 名 = pytest 函数名，并落到具体 `test_*.py`
- 模块根 `__test__/TEST_CASES.md` 索引公开 API（对齐 `API.md`）
- 包内 suite 只测本包；不测他模块职责
- 不要再新增 `test_cases.yaml`

---

## 8A. 调度模块：performance 与 dispatch 配置

适用于 `backtest_engine` 及类似调度 Facade。

| 层级 | 职责 | 示例 |
|------|------|------|
| Engine | base defaults + dataclass validate/resolve | `EntityBasedPerformance.base().merge(...).validate()` |
| 应用模块 | 性能基准调优配置（用户不可改） | `tag/settings/dispatch.yaml` |
| 用户 settings | 业务字段 only | `update_mode`、`run_options.dry_run` |

**禁止：**
- `settings["performance"]` 传入 engine
- engine 读取 global `worker.json` dispatch 段
- 模块内 re-export infra 空壳（`from core.infra.x import Y` 单独成文件）

**进度：**
- engine 内统一计算；`enable_progress_display` 只控制 CMD 输出
- slice 细粒度 unit 通过 payload hook 回调 engine reporter

---

## 9. 文档规范

### 9.1 文档字符串

**原则：** 说清楚「做什么」即可。函数名、参数名、类型注解、返回值类型已经表达的信息，不要在 docstring 里再写一遍。

| 写 | 不写 |
|----|------|
| 一句话职责 / 行为 | `Args` / `Returns` 复述签名 |
| 非显而易见的约束、算法要点 | `Examples` / 用法示例 |
| 仅在异常含义不直观时写 `Raises` | 对外 API 的完整契约（见 `api.yaml`） |

```python
def calculate_return(prices: pd.Series, method: str = "simple") -> pd.Series:
    """计算收益率序列（支持 simple / log）。"""
    pass


def resolve_for_planning(performance: dict, capacity: MachineCapacity) -> dict:
    """将 performance 中的 auto 字段解析为具体数值，供 planner 使用。"""
    pass
```

内部实现函数：同上，保持简短。**不要**在代码里写 usage example。

### 9.2 类文档

与函数相同：类 docstring 一句话说明职责；公开 Facade 的用法与参数见 `api.yaml`、模块 `OVERVIEW.md`。

```python
class BacktestEngine:
    """回测调度 Facade：entity_based / slice_based 两种执行模式。"""

    @staticmethod
    def run(mode: str, jobs: list, execute_fn: ExecuteFn, **kwargs) -> RunResult:
        """按 mode 分发到 entity_based 或 slice_based pipeline。"""
        ...
```

### 9.3 模块文档

**核心模块（`core/modules/*`）：** 清单与放置以 [`docs/module-doc-standard.md`](docs/module-doc-standard.md) 为准。根目录 `README.md` / `API.md` / `glossary.yaml`，设计目标、方案思路与选型决策写在 `docs/DECISIONS.md`，不再单独维护 `DESIGN.md` 或 `api.yaml`。

---

## 10. 导入规范

### 10.1 导入原则

1. **优先绝对导入**
   ```python
   # ✅ 推荐
   from core.infra.db.contracts import DatabaseManager

   # ❌ 避免
   from ..db.db_manager import DatabaseManager
   ```

2. **避免循环导入**
   - 使用延迟导入（在函数内部导入）
   - 重构模块结构，提取公共部分

3. **按需导入重型库**
   ```python
   # ✅ 推荐：在需要时导入
   def process_dataframe(data):
       import pandas as pd  # 只在此函数内使用
       df = pd.DataFrame(data)
       return df

   # ❌ 避免：顶层导入不常用的库
   import pandas as pd  # 如果模块大部分函数不需要
   ```

4. **禁止 re-export 空壳**
   ```python
   # ✅ 直接使用 infra
   from core.infra.machine_capacity import MachineInfo

   # ❌ 模块内仅做转发的空壳文件
   # core/modules/foo/core/shared/machine_info.py
   from core.infra.machine_capacity import MachineInfo  # 仅此一行 — 应删除，调用方直引 infra
   ```

### 10.2 导入顺序示例

```python
"""
模块文档字符串
"""

# 1. 标准库
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, ClassVar  # 新建优先 list/dict、X | None

# 2. 第三方库
import numpy as np
import pandas as pd
from sqlalchemy import create_engine

# 3. 本项目内部模块（Facade / contracts，勿深挖 core.* 实现）
from core.infra.db import DatabaseManager
from core.infra.utils import Utils
from core.infra.ai.contracts import AiError  # 领域异常：仅当确需按类型分支

# 4. 本包常量与契约类型
from .constants import MAX_RETRY, DEFAULT_TIMEOUT
from .contracts import BacktestResult, StockInfo

# 模块级常量
MODULE_VERSION = "1.0.0"
DEFAULT_CONFIG = {"timeout": 30}

# 模块级 logger
logger = logging.getLogger(__name__)
```

---

## 附录：代码审查清单

在提交代码前，请确认以下清单：

### 命名
- [ ] 变量、函数、类命名符合规范
- [ ] 函数名清晰表达意图
- [ ] 避免使用缩写（除非广泛认可的如 id, url）

### 结构
- [ ] 文件组织符合模块结构规范
- [ ] 类的职责单一
- [ ] 函数长度不超过 50 行（复杂逻辑除外）

### 文档
- [ ] 公开类/方法有一句 docstring（说明做什么，不重复签名）
- [ ] 不在代码里写 Examples；对外契约在 `api.yaml`
- [ ] 复杂逻辑有行内/块注释说明

### 测试
- [ ] 单元测试覆盖公开方法
- [ ] 测试命名清晰
- [ ] 边界条件有测试

### 错误处理
- [ ] Facade / 库内失败用 raise；未发明全库根异常树
- [ ] 领域异常在模块 contracts，且调用方确有按类型分支的需要
- [ ] 异常信息有上下文；`except` 内 raise 带 `from`
- [ ] `except Exception` 仅在边界；操作者结论用 print，诊断用 logger
- [ ] BFF 元组返回未渗进 core Facade

### 类型注解
- [ ] 公开 Facade / contracts 方法参数与返回值有注解
- [ ] `= None` 的注解含 `None`；共享可变类属性用 `ClassVar`
- [ ] 新建代码优先内置泛型与 `X | None`；同文件不混旧拼写
- [ ] 稳定结构用 dataclass / TypedDict，少用长期 `Dict[str, Any]`

---

## 版本历史

| 版本 | 日期 | 修改内容 |
|------|------|----------|
| 1.6 | 2026-11-30 | 第 5.5–5.6、第 7.1–7.2：按现网约定统一错误分层与类型注解；删除文档-only 全库异常树 |
| 1.5 | 2026-10-08 | 第 7.3 节：print 给终端操作者，logger 给开发诊断 |
| 1.4 | 2026-10-07 | 第 13 节：旧键的拒绝分支和点名旧键的测试一并删除 |
| 1.2 | 2026-10-07 | 增加第 13 节：定期代码清理 |
| 1.1 | 2026-09-12 | 1.1：标识符英文；注释与文档中文 |
| 1.0 | 2026-06-26 | 初始版本 |

---

## 11. 版本管理规范

### 11.1 版本号更新规则

**版本号格式：**
- 遵循语义化版本规范：`MAJOR.MINOR.PATCH`
- 格式示例：`0.4.1`, `1.0.0`, `2.3.5`

**更新规则：**

| 变更类型 | 是否更新版本号 | 示例 | 说明 |
|---------|---------------|------|------|
| 小改动（修复bug、优化代码） | ❌ 不更新 | 修复文档错误、优化性能 | 不影响API |
| 分支没变（同一开发分支） | ❌ 不更新 | 同一分支上的多次提交 | 未发布新版本 |
| 中版本变化（新增功能、重构API） | ✅ 更新 | 0.3.0 → 0.4.0 | MINOR版本增加 |
| 大版本变化（架构变更） | ✅ 更新 | 0.4.0 → 1.0.0 | MAJOR版本增加 |
| 补丁版本（修复bug） | ✅ 更新 | 0.4.0 → 0.4.1 | PATCH版本增加（已发布版本） |

### 11.2 版本号更新时机

**何时更新版本号：**
- ✅ 新功能发布时
- ✅ API重构时
- ✅ 架构变更时
- ✅ 已发布版本修复bug时

**何时不更新版本号：**
- ❌ 开发过程中的小改动
- ❌ 同一分支的多次提交
- ❌ 文档更新
- ❌ 代码优化（不影响功能）

### 11.3 0.x版本兼容性规则

**开发阶段规则：**
- 0.x版本表示开发阶段
- ✅ 可以颠覆性改动
- ✅ 直接删除旧API
- ✅ 不保留向后兼容
- ⚠️ 1.x版本开始需要向后兼容

**示例：**
```python
# ✅ 推荐：0.x版本直接改动
# 旧版本 0.3.0
# find_file("config.yaml")  # 平铺API

# 新版本 0.4.0
# Discovery.file.find_file("config.yaml")  # namespace API

# 直接删除旧API，不保留proxy

# ⚠️ 1.x版本需要向后兼容
# 旧版本 1.0.0
# find_file("config.yaml")

# 新版本 1.1.0
# Discovery.file.find_file("config.yaml")

# 保留旧API，添加废弃警告
def find_file(*args, **kwargs):
    """已废弃，请使用 Discovery.file.find_file"""
    warnings.warn("find_file is deprecated, use Discovery.file.find_file", DeprecationWarning)
    return Discovery.file.find_file(*args, **kwargs)
```

---

## 12. 注释规范

### 12.1 注释原则

**核心原则：**
- **简洁必要**：只保留必要的注释
- **避免冗余**：不重复已在文档中说明的内容
- **解释复杂逻辑**：注释复杂算法和特殊处理

### 12.2 注释分类规则

| 注释类型 | 是否保留 | 说明 | 示例 |
|---------|---------|------|------|
| 复杂逻辑注释 | ✅ 保留 | 解释复杂算法、特殊处理逻辑 | 解释为什么使用对数加权 |
| 模块文档 | ✅ 保留 | 模块级别的说明 | 模块功能、依赖关系 |
| 类文档 | ✅ 保留 | 类职责、使用方式 | 类的主要功能 |
| 函数文档 | ✅ 保留 | 简短功能说明 | 函数的主要目的 |
| 冗余参数注释（Args） | ❌ 删除 | 参数已在api.yaml中说明 | 参数类型和说明 |
| 冗余返回值注释（Returns） | ❌ 删除 | 返回值已在api.yaml中说明 | 返回值类型和说明 |
| 冗余示例注释（Examples） | ❌ 删除 | 示例已在api.yaml中提供 | 使用示例 |
| 冗余注意事项（Note） | ❌ 删除 | 注意事项应在文档中说明 | 使用注意 |
| 行内注释 | ⚠️ 谨慎使用 | 仅解释复杂逻辑 | 解释特殊处理 |

### 12.3 注释示例

**✅ 推荐：简洁必要的注释**
```python
def calculate_weighted_average(prices: List[float], weights: List[float]) -> float:
    """
    计算加权平均值
    """
    # 使用对数加权避免数值溢出（复杂逻辑需要注释）
    log_weights = np.log(weights + 1e-10)
    return np.sum(prices * np.exp(log_weights)) / np.sum(np.exp(log_weights))

def find_file(filename: str) -> Path:
    """
    查找文件
    """
    return self._file_manager.find_file(filename)
```

**❌ 禁止：冗余注释**
```python
def find_file(filename: str) -> Path:
    """
    查找文件

    Args:
        filename: 文件名  # ❌ 冗余，已在 api.yaml 中说明

    Returns:
        文件路径  # ❌ 冗余，已在 api.yaml 中说明

    Examples:  # ❌ 冗余，已在 api.yaml 中提供
        >>> find_file("config.yaml")
        /path/to/config.yaml

    Note:  # ❌ 冗余，应在文档中说明
        该函数会递归搜索
    """
    return self._file_manager.find_file(filename)
```

### 12.4 文档位置规则

**文档职责分离：**

| 文档位置 | 内容 | 示例 |
|---------|------|------|
| `api.yaml` | 对外 API：签名、参数、返回值、异常、示例 | Facade 契约 |
| `OVERVIEW.md` | 使用者快速入门 | 集成示例、边界说明 |
| `docs/ARCHITECTURE.md` | 架构与目录 | 维护者 |
| 代码 docstring | 一句话说明做什么；非显而易见的行为 | 内部 helper |

**避免重复：**
- ❌ docstring 里写 `Args`/`Returns`/`Examples` 复述签名或 `api.yaml`
- ✅ 类型注解 + 命名自解释时，docstring 可仅一行
- ✅ 行内注释只解释复杂逻辑

---

## 13. 定期代码清理

隔一段时间按本节清一轮。不设行数指标。0.4.3 已经清过一轮；以后只清下面列出的水分，不为了变瘦去砍还在用的功能。

一次只做可复查的一步。标了 TODO 的未来工作留着。UI 和 CLI 都没有入口的旧逻辑，先列清单，确认后再删。

范围：`core/modules`、`core/infra`。判断「有没有人用」时，把 UI（`core/ui`）和 CLI（`core/modules/cli`、BFF 路由）算进调用方。

### 13.1 思路

- 先标未来要做的，再删没有标记、也没有调用的代码。
- 0.x 不保留旧形状、旧字段、旧入口。细则见 [11.3](#113-0x版本兼容性规则) 与 [`CORE_MODULE_STANDARDS.md`](CORE_MODULE_STANDARDS.md) 指标 13。
- 引用方向先看清楚，再谈抽公共实现。`infra` 不引用 `modules`。跨模块只走对方的模块级 API。
- 同一概念先统一名字，再决定要不要抽一份实现。名字不同、其实是两件事的，保持分开。
- 文档按 [`docs/module-doc-standard.md`](docs/module-doc-standard.md) 收口。
- 骨架相同、载荷不同的平行实现记下来，不抽一个大基类。
- 测试跟着生产代码一起看。只为 legacy、兼容垫片或已删功能而存在的用例，不算「还有人调用」。

### 13.2 步骤

**1. 未来工作标成 TODO**

还没做、以后要做的，在代码里写 `TODO`（或放在 `docs/notes/`，并写明尚未实现）。清理时不要把它当成死代码，也不要在这一轮里实现它。

**2. 删掉没有调用、也没有保留标记的代码**

没有调用方，也没有 TODO 或其他明确的保留标记，就删。模块 Facade、`API.md` 里的公开入口，以及覆盖现行行为的测试，算调用方。只覆盖本条已删代码的测试不算。

**3. UI 和 CLI 都没用到的逻辑**

目的是清旧的 legacy，不是清内部 helper。UI 和 CLI 都到不了、但代码里还有调用或看起来像一项功能的，先列清单。确认之后再删。调查这一步不删。

确认删掉的功能，只测这条路径的用例同一轮删掉。测试名或注释里的 legacy 不足以删除：先看它断言的是现行行为还是旧路径。

**4. 删掉试图兼容的代码**

删的是那些为了让旧用户空间还能跑、去接受旧形状、旧字段、旧别名或旧 API 的代码，也包括为了点名某个旧键而写的拒绝分支。0.x 允许打断旧设置，使用者重新跑。旧代码删掉之后，仓库里不再出现这个旧键。

留下的：缺必填字段、未知枚举值这类现行校验；依赖不可用时的当前降级（例如数据库不可用时的行情元数据回退）。校验信息里不写退役的名字。

测试跟着删。只为某个旧键而写的用例，无论它断言「还能跑」还是「会被拒绝」，都删。缺字段、未知值的用例留下，输入用一个本来就不存在的名字，不用以前的字段名。

**5. 清理反向引用和穿透引用**

| 叫法 | 含义 | 要求 |
|------|------|------|
| 反向引用 | `infra` 去 import `modules` | 禁止。依赖只能从模块指向 infra |
| 穿透引用 | 跨模块直接 import 对方没有放进 Facade / `contracts` 的类或方法 | 禁止。只走该模块公开的模块级 API |

未在 `module_info.yaml` 声明的模块依赖一并补上或去掉。导入写法见 [第 10 节](#10-导入规范)。

**6. 审计重复实现和可抽取的抽象**

同一行为写了多份，或复制之后只改了名字，抽到已有的一处（模块内一处，或已有的 infra）。调用次数多本身不用合并。只有生命周期像、记录形状不同的，保持分开，在当次清理说明里写一句为什么不并。

**7. 改用已有的外部依赖**

`core.infra.utils`、`project_context` 以及其他 infra 已经做了的事，删掉模块里的另一份，改为调用 infra。不要再包一层 re-export 空壳（见 [10.1](#101-导入原则)）。

**8. 同一概念只用一个名字**

同一事物在磁盘、API、UI、文档里各叫各的，选定已经在用的那个名字，同一次改完，不留别名。对外名词更新 `glossary.yaml`。不同概念共用一个词的，不要并成一个。

**9. 清理并合并文档**

按 [`docs/module-doc-standard.md`](docs/module-doc-standard.md)。设计与决策写进 `docs/DECISIONS.md`，不单独维护 `DESIGN.md`。和现行规则冲突的过程稿删掉。`docs/notes/` 只放还没做的设计，不作为对外契约。`README.md` 用文字，不放代码块。

### 13.3 检查

- [ ] TODO 未来工作还在，这一轮没有顺手实现
- [ ] 无调用且无保留标记的代码已删；只覆盖这些代码的测试已删
- [ ] UI / CLI 都未使用的 legacy 已列表并确认后才删，对应测试同一轮删
- [ ] 接受旧形状的兼容代码已删；点名旧键的拒绝分支和对应测试已删；缺字段、未知值的测试还在
- [ ] infra 不引用 modules；跨模块没有穿透到未公开的类或方法
- [ ] 同一行为没有各写一份；形状不同的平行实现有一句不合并的理由
- [ ] utils / project_context 已覆盖的功能没有在模块里再写一份
- [ ] 同一概念只有一个名字，没有留下别名
- [ ] 文档符合模块文档规范，设计与决策在 `DECISIONS.md`
