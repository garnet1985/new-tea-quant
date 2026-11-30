"""BaseDataContract / BaseTimeSeriesContract 行为测（实现测）。"""
from __future__ import annotations

import sys
from unittest.mock import Mock

import pytest

pytestmark = pytest.mark.force_run

import importlib.util

if importlib.util.find_spec("pandas") is None:
    import types

    sys.modules["pandas"] = types.ModuleType("pandas")

from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import (
    BaseDataContract,
    ContractType,
    ContractScope,
)
from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader


class TestBaseDataContractBasics:
    """测试 BaseDataContract 的基础功能。"""

    def test_contract_initialization(self):
        """测试 contract 初始化。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 验证 contract_id 存在且唯一
        assert contract.contract_id is not None
        assert "stock.kline.daily" in contract.contract_id

        # 验证 meta 信息
        assert contract.meta.key == "stock.kline.daily"
        assert contract.meta.display_name == "股票日K线"

    def test_contract_meta_properties(self):
        """测试 contract meta 属性。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 验证 meta 属性
        assert contract.meta.key == "stock.kline.daily"
        assert contract.meta.type == ContractType.TIME_SERIES
        assert contract.meta.scope == ContractScope.PER_ENTITY
        assert contract.meta.loader is not None

    def test_contract_runtime_initialization(self):
        """测试 contract runtime 初始化。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 验证 runtime 初始状态（空）
        assert contract.runtime.start_time is None
        assert contract.runtime.end_time is None
        assert contract.runtime.entity_ids is None

    def test_add_runtime(self):
        """测试 add_runtime()：添加 runtime。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 添加 runtime
        runtime = {
            "start_time": "20200101",
            "end_time": "20201231",
            "entity_ids": ["600000.SH"],
            "nope": "a",
        }

        result = contract.add_runtime(runtime)

        # 验证链式调用
        assert result is contract

        # 验证 runtime 信息
        assert contract.runtime.start_time == "20200101"
        assert contract.runtime.end_time == "20201231"
        assert contract.runtime.entity_ids == ["600000.SH"]

        # 验证动态字段
        assert hasattr(contract.runtime, "nope")
        assert contract.runtime.nope == "a"

    def test_is_global(self):
        """测试 is_global()：检查 scope。"""
        issuer = ContractIssuer()
        issuer.discover()

        # Global scope
        global_contract = issuer.get_contract("stock.list")
        assert global_contract.is_global() is True

        # Per entity scope
        per_entity_contract = issuer.get_contract("stock.kline.daily")
        assert per_entity_contract.is_global() is False

    def test_is_time_series(self):
        """测试 is_time_series()：检查 type。"""
        issuer = ContractIssuer()
        issuer.discover()

        # Time series
        time_series_contract = issuer.get_contract("stock.kline.daily")
        assert time_series_contract.is_time_series() is True

        # Non time series
        non_time_series_contract = issuer.get_contract("stock.list")
        assert non_time_series_contract.is_time_series() is False

    def test_runtime_fingerprint(self):
        """测试 runtime_fingerprint：缓存标识。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 初始状态：fingerprint 为 None
        assert contract.runtime_fingerprint is None

        # 添加 runtime
        contract.add_runtime({
            "start_time": "20200101",
            "end_time": "20201231",
            "entity_ids": ["600000.SH"],
            "nope": "a",
        })

        # 验证 fingerprint 已更新
        fingerprint = contract._calculate_runtime_fingerprint()
        assert fingerprint is not None
        assert isinstance(fingerprint, str)
        assert len(fingerprint) == 64  # SHA256 hex string

        # 相同的 runtime 应该产生相同的 fingerprint
        fingerprint2 = contract._calculate_runtime_fingerprint()
        assert fingerprint == fingerprint2

        # 不同的 runtime 应该产生不同的 fingerprint
        contract.add_runtime({
            "start_time": "20210101",
            "end_time": "20211231",
            "entity_ids": ["600000.SH"],
            "nope": "a",
        })
        fingerprint3 = contract._calculate_runtime_fingerprint()
        assert fingerprint3 != fingerprint

    def test_contract_id_uniqueness(self):
        """测试 contract_id：唯一标识。"""
        issuer = ContractIssuer()
        issuer.discover()

        # 创建两个相同 key 的 contract
        contract1 = issuer.get_contract("stock.kline.daily")
        contract2 = issuer.get_contract("stock.kline.daily")

        # 验证 contract_id 不同
        assert contract1.contract_id != contract2.contract_id


class TestBaseDataContractFillInData:
    """测试 BaseDataContract 的数据加载功能。"""

    def test_fill_in_data_global_scope(self):
        """测试 fill_in_data()：加载 global scope 数据。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.list")

        # Mock loader class and instance
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [{"id": "600000.SH", "name": "浦发银行", "list_status": "L", "list_date": "19991110", "delist_date": None}]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载数据
        contract.fill_in_data()

        # 验证 loader 被调用
        mock_loader_instance.load.assert_called_once()

        # 验证数据已加载
        assert contract.data is not None
        assert contract.is_loaded is True

    def test_fill_in_data_per_entity_single(self):
        """测试 fill_in_data()：加载单个 entity 数据。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader class and instance
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 添加 runtime（单个 entity）
        contract.add_runtime({
            "entity_ids": ["600000.SH"],
            "nope": "a",
        })

        # 加载数据
        contract.fill_in_data()

        # 验证 loader 被调用（单个 entity 应该调用 load）
        mock_loader_instance.load.assert_called_once()

        # 验证参数包含 entity_id
        call_args = mock_loader_instance.load.call_args[0][0]
        assert call_args["entity_id"] == "600000.SH"

        # 验证数据已加载
        assert contract.data is not None
        assert contract.is_loaded is True

    def test_fill_in_data_per_entity_multiple(self):
        """测试 fill_in_data()：加载多个 entity 数据。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader class and instance
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load_batch.return_value = {
            "600000.SH": [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}],
            "600001.SH": [{"date": "20200101", "open": 20.0, "high": 20.0, "low": 20.0, "close": 20.0, "pre_close": 20.0, "volume": 1000}],
        }
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 添加 runtime（多个 entity）
        entity_ids = ["600000.SH", "600001.SH"]
        contract.add_runtime({
            "entity_ids": entity_ids,
            "nope": "a",
        })

        # 加载数据
        contract.fill_in_data()

        # 验证 loader 被调用（多个 entity 应该调用 load_batch）
        mock_loader_instance.load_batch.assert_called_once()

        # 验证参数
        call_args = mock_loader_instance.load_batch.call_args
        assert call_args[0][0] == entity_ids  # 第一个位置参数
        assert call_args[0][1]["nope"] == "a"

        # 验证数据已加载
        assert contract.data is not None
        assert "600000.SH" in contract.data
        assert "600001.SH" in contract.data

    def test_fill_in_data_with_runtime_parameter(self):
        """测试 fill_in_data()：通过参数传递 runtime。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader class and instance
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 通过参数传递 runtime
        contract.fill_in_data(runtime={
            "entity_ids": ["600000.SH"],
            "nope": "a",
        })

        # 验证 loader 被调用
        mock_loader_instance.load.assert_called_once()

        # 验证数据已加载
        assert contract.data is not None

    def test_fill_in_data_caching(self):
        """测试 fill_in_data()：缓存机制。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader class and instance
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 第一次加载
        contract.fill_in_data(runtime={
            "entity_ids": ["600000.SH"],
            "nope": "a",
        })

        assert mock_loader_instance.load.call_count == 1

        # 第二次加载（相同 runtime，应该使用缓存）
        contract.fill_in_data()

        # loader 不应该被再次调用
        assert mock_loader_instance.load.call_count == 1

    def test_fill_in_data_force_reload(self):
        """测试 fill_in_data()：强制重新加载。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader class and instance
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 第一次加载
        contract.fill_in_data(runtime={
            "entity_ids": ["600000.SH"],
            "nope": "a",
        })

        assert mock_loader_instance.load.call_count == 1

        # 强制重新加载
        contract.fill_in_data(force_reload=True)

        # loader 应该被再次调用
        assert mock_loader_instance.load.call_count == 2

    def test_fill_in_data_missing_runtime_per_entity(self):
        """测试 fill_in_data()：缺少 runtime 参数（per_entity）。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader
        mock_loader = Mock(spec=BaseDataContractLoader)
        contract.meta.loader = mock_loader

        # 尝试加载（per_entity 需要 entity_ids）
        with pytest.raises(ValueError, match="需要 runtime.entity_ids"):
            contract.fill_in_data()

    def test_fill_in_data_missing_loader(self):
        """测试 fill_in_data()：缺少 loader。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 移除 loader
        contract.meta.loader = None

        # 尝试加载
        with pytest.raises(ValueError, match="没有定义 loader"):
            contract.fill_in_data(runtime={"entity_ids": ["600000.SH"]})


class TestBaseTimeSeriesContract:
    """测试 BaseTimeSeriesContract 的时间序列功能。"""

    def test_get_time_window(self):
        """测试 get_time_window()：获取时间窗口。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 未设置时间窗口
        window = contract.get_time_window()
        assert window is None

        # 设置时间窗口
        contract.add_runtime({
            "start_time": "20200101",
            "end_time": "20201231",
            "entity_ids": ["600000.SH"],
        })

        window = contract.get_time_window()
        assert window is not None
        assert window.start == "20200101"
        assert window.end == "20201231"

    def test_normalize_as_of_standard_format(self):
        """测试 normalize_as_of()：标准化标准格式。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # YYYYMMDD 格式
        result = contract.normalize_as_of("20200101")
        assert result == "20200101"

        # YYYY-MM-DD 格式
        result = contract.normalize_as_of("2020-01-01")
        assert result == "20200101"

    def test_normalize_as_of_quarter_format(self):
        """测试 normalize_as_of()：标准化季度格式。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 季度格式（转换为季度第一天）
        result = contract.normalize_as_of("2020Q1")
        assert result == "20200101"

        result = contract.normalize_as_of("2020Q4")
        assert result == "20201001"

    def test_get_base_time_field(self):
        """测试 get_base_time_field()：获取时间轴字段名。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 默认返回 "date"（未指定 specific.time_axis_field）
        field = contract.get_base_time_field()
        assert field == "date"

        # 设置 runtime.base_time_field（优先级最高）
        contract.add_runtime({
            "base_time_field": "ann_date",
            "entity_ids": ["600000.SH"],
        })

        field = contract.get_base_time_field()
        assert field == "ann_date"

    def test_get_time_format(self):
        """测试 get_time_format()：获取时间格式。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 默认为 None（未指定）
        time_format = contract.get_time_format()
        assert time_format is None

        # 设置 runtime.time_format
        contract.add_runtime({
            "time_format": "YYYYMMDD",
            "entity_ids": ["600000.SH"],
        })

        time_format = contract.get_time_format()
        assert time_format == "YYYYMMDD"


class TestErrorHandling:
    """测试错误处理场景。"""

    def test_get_contract_nonexistent_key(self):
        """测试错误处理：不存在的 key。"""
        issuer = ContractIssuer()
        issuer.discover()

        # 不存在的 key 应该抛出 KeyError
        with pytest.raises(KeyError, match="不存在"):
            issuer.get_contract("nonexistent.key")

    def test_missing_meta_field(self):
        """测试错误处理：缺少必要字段。"""
        invalid_declaration = {}

        with pytest.raises(ValueError, match="缺少.*meta"):
            BaseDataContract(invalid_declaration)

    def test_missing_meta_key(self):
        """测试错误处理：缺少 meta.key。"""
        invalid_declaration = {
            "meta": {
                "type": "time_series",
                "scope": "global",
            }
        }

        with pytest.raises(ValueError, match="缺少.*key"):
            BaseDataContract(invalid_declaration)

    def test_invalid_meta_type(self):
        """测试错误处理：无效的 meta.type。"""
        invalid_declaration = {
            "meta": {
                "key": "test.key",
                "type": "invalid_type",
                "scope": "global",
            }
        }

        with pytest.raises(ValueError, match="meta.type"):
            BaseDataContract(invalid_declaration)

    def test_invalid_meta_scope(self):
        """测试错误处理：无效的 meta.scope。"""
        invalid_declaration = {
            "meta": {
                "key": "test.key",
                "type": "time_series",
                "scope": "invalid_scope",
            }
        }

        with pytest.raises(ValueError, match="meta.scope"):
            BaseDataContract(invalid_declaration)

    def test_invalid_runtime_missing_entity_ids(self):
        """测试错误处理：per_entity 缺少 entity_ids。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader
        mock_loader = Mock(spec=BaseDataContractLoader)
        contract.meta.loader = mock_loader

        # 尝试加载（缺少 entity_ids）
        with pytest.raises(ValueError, match="需要 runtime.entity_ids"):
            contract.fill_in_data()

    def test_register_invalid_declaration(self):
        """测试错误处理：注册无效的 declaration。"""
        issuer = ContractIssuer()

        # 创建无效的 declaration（缺少 type）
        invalid_declaration = {
            "meta": {
                "key": "test.key",
                "scope": "global",
            }
        }

        # 应该抛出 ValueError
        with pytest.raises(ValueError, match="验证失败"):
            issuer.register_custom_declaration(invalid_declaration)


class TestEdgeCases:
    """测试边界条件。"""

    def test_multiple_discover_calls(self):
        """测试多次调用 discover()。"""
        issuer = ContractIssuer()

        # 第一次 discover
        issuer.discover()
        keys1 = issuer.list_available_keys()

        # 第二次 discover
        issuer.discover()
        keys2 = issuer.list_available_keys()

        # 应该得到相同的结果
        assert keys1 == keys2

    def test_get_declaration(self):
        """测试 get_declaration()：获取 declaration 字典。"""
        issuer = ContractIssuer()
        issuer.discover()

        declaration = issuer.get_declaration("stock.kline.daily")

        # 验证返回类型
        assert isinstance(declaration, dict)
        assert "meta" in declaration
        assert declaration["meta"]["key"] == "stock.kline.daily"
        assert declaration["meta"]["list_data_key"] == "stock.list"

    def test_get_list_data_key(self):
        """per_entity → list_data_key；index / stock。"""
        assert ContractIssuer.get_list_data_key("stock.kline.daily") == "stock.list"
        assert ContractIssuer.get_list_data_key("index.kline.daily") == "index.list"
        assert ContractIssuer.get_list_data_key("index.weight.daily") == "index.list"

    def test_get_list_data_key_rejects_global(self):
        with pytest.raises(ValueError, match="list_data_key"):
            ContractIssuer.get_list_data_key("stock.list")

    def test_get_declaration_nonexistent_key(self):
        """测试 get_declaration()：获取不存在的 key。"""
        issuer = ContractIssuer()
        issuer.discover()

        # 不存在的 key 应该抛出 KeyError
        with pytest.raises(KeyError, match="不存在"):
            issuer.get_declaration("nonexistent.key")

    def test_contract_with_empty_specific(self):
        """测试 contract 的 specific 为空。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # specific 默认为空实例
        assert contract.specific is not None

    def test_add_runtime_with_extra_fields(self):
        """测试 add_runtime()：包含额外字段。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 添加包含额外字段的 runtime
        contract.add_runtime({
            "entity_ids": ["600000.SH"],
            "nope": "a",
            "custom_field": "custom_value",
        })

        # 验证基础字段
        assert contract.runtime.entity_ids == ["600000.SH"]

        # 验证额外字段
        assert hasattr(contract.runtime, "nope")
        assert contract.runtime.nope == "a"
        assert hasattr(contract.runtime, "custom_field")
        assert contract.runtime.custom_field == "custom_value"

    def test_get_entity_data_global_scope(self):
        """测试 get_entity_data()：global scope。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.list")

        # Mock 数据
        contract.data = [{"symbol": "600000.SH", "name": "浦发银行"}]

        # Global scope 应该返回相同数据
        data = contract.get_entity_data("any_entity_id")
        assert data == contract.data

    def test_get_entity_data_per_entity_scope(self):
        """测试 get_entity_data()：per_entity scope。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock 数据（per_entity 格式）
        contract.data = {
            "600000.SH": [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}],
            "600001.SH": [{"date": "20200101", "open": 20.0, "high": 20.0, "low": 20.0, "close": 20.0, "pre_close": 20.0, "volume": 1000}],
        }

        # 获取特定 entity 数据
        data = contract.get_entity_data("600000.SH")
        assert data == [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}]

        # 获取不存在的 entity
        data = contract.get_entity_data("nonexistent.SH")
        assert data is None

    def test_get_entities_data_global_scope(self):
        """测试 get_entities_data()：global scope。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.list")

        # Mock 数据和 runtime
        contract.data = [{"symbol": "600000.SH", "name": "浦发银行"}]
        contract.runtime.entity_ids = ["600000.SH", "600001.SH"]

        # Global scope 应该返回所有 entity 映射到相同数据
        entities_data = contract.get_entities_data()
        assert entities_data is not None
        assert len(entities_data) == 2
        assert entities_data["600000.SH"] == contract.data
        assert entities_data["600001.SH"] == contract.data

    def test_get_entities_data_per_entity_scope(self):
        """测试 get_entities_data()：per_entity scope。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock 数据
        contract.data = {
            "600000.SH": [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}],
            "600001.SH": [{"date": "20200101", "open": 20.0, "high": 20.0, "low": 20.0, "close": 20.0, "pre_close": 20.0, "volume": 1000}],
        }

        # 获取所有 entities 数据
        entities_data = contract.get_entities_data()
        assert entities_data is not None
        assert len(entities_data) == 2
        assert "600000.SH" in entities_data
        assert "600001.SH" in entities_data


class TestIntegration:
    """测试集成场景。"""

    def test_full_workflow_time_series(self):
        """测试完整工作流：时间序列 contract。"""
        issuer = ContractIssuer()
        issuer.discover()

        # 1. 获取 contract
        contract = issuer.get_contract("stock.kline.daily")

        # 2. 验证 meta
        assert contract.meta.key == "stock.kline.daily"
        assert contract.is_time_series() is True
        assert contract.is_global() is False

        # 3. 添加 runtime
        contract.add_runtime({
            "start_time": "20200101",
            "end_time": "20201231",
            "entity_ids": ["600000.SH"],
            "nope": "a",
        })

        # 4. 验证 runtime
        assert contract.runtime.start_time == "20200101"
        assert contract.runtime.end_time == "20201231"
        assert hasattr(contract.runtime, "nope")
        assert contract.runtime.nope == "a"

        # 5. 获取时间窗口
        window = contract.get_time_window()
        assert window is not None
        assert window.start == "20200101"
        assert window.end == "20201231"

        # 6. 标准化时间
        normalized = contract.normalize_as_of("2020-01-01")
        assert normalized == "20200101"

    def test_full_workflow_non_time_series(self):
        """测试完整工作流：非时间序列 contract。"""
        issuer = ContractIssuer()
        issuer.discover()

        # 1. 获取 contract
        contract = issuer.get_contract("stock.list")

        # 2. 验证 meta
        assert contract.meta.key == "stock.list"
        assert contract.is_time_series() is False
        assert contract.is_global() is True

        # 3. 加载数据（global scope 不需要 runtime）
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [{"id": "600000.SH", "name": "浦发银行", "list_status": "L", "list_date": "19991110", "delist_date": None}]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        contract.fill_in_data()

        # 4. 验证数据
        assert contract.data is not None
        assert contract.is_loaded is True

    def test_runtime_fingerprint_change_detection(self):
        """测试 runtime fingerprint 变化检测。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader class and instance
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 第一次加载
        contract.fill_in_data(runtime={
            "entity_ids": ["600000.SH"],
            "nope": "a",
        })

        assert mock_loader_instance.load.call_count == 1

        # 更改 runtime
        contract.add_runtime({
            "entity_ids": ["600000.SH"],
            "nope": "b",
        })

        # 再次加载（runtime 已更新，应该重新加载）
        contract.fill_in_data()


class TestBaseTimeSeriesContractUntilAPI:
    """测试 BaseTimeSeriesContract 的 until 和 reset_cursor API。"""

    def test_until_not_loaded(self):
        """测试 until()：未加载时应该抛出错误。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 未加载，应该抛出 ValueError
        with pytest.raises(ValueError, match="未加载"):
            contract.until(as_of="20200101")

    def test_until_global_scope(self):
        """测试 until()：global scope PIT 数据。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("trade.calendar")

        # Mock loader
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "is_open": True},
            {"date": "20200201", "is_open": True},
        ]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data()

        # until
        pit_data = contract.until(as_of="20200101")

        # 验证：global scope 使用 "_global" key
        assert isinstance(pit_data, dict)
        assert "_global" in pit_data
        assert isinstance(pit_data["_global"], list)

    def test_until_per_entity_scope(self):
        """测试 until()：per_entity scope PIT 数据。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load_batch.return_value = {
            "600000.SH": [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}],
            "600001.SH": [{"date": "20200115", "open": 20.0, "high": 20.0, "low": 20.0, "close": 20.0, "pre_close": 20.0, "volume": 1000}],
        }
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH", "600001.SH"]})

        # until
        pit_data = contract.until(as_of="20200101")

        # 验证：per_entity scope 使用 entity_id 作为 key
        assert isinstance(pit_data, dict)
        assert "600000.SH" in pit_data
        assert "600001.SH" in pit_data

    def test_until_cumulative_scanning(self):
        """测试 until()：累进扫描（多次 until）。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        # 单个 entity 时调用 load()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
            {"date": "20200201", "open": 11.0, "high": 11.0, "low": 11.0, "close": 11.0, "pre_close": 11.0, "volume": 1000},
            {"date": "20200301", "open": 12.0, "high": 12.0, "low": 12.0, "close": 12.0, "pre_close": 12.0, "volume": 1000},
        ]
        # 多个 entity 时调用 load_batch()
        mock_loader_instance.load_batch.return_value = {
            "600000.SH": [
                {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
                {"date": "20200201", "open": 11.0, "high": 11.0, "low": 11.0, "close": 11.0, "pre_close": 11.0, "volume": 1000},
                {"date": "20200301", "open": 12.0, "high": 12.0, "low": 12.0, "close": 12.0, "pre_close": 12.0, "volume": 1000},
            ],
        }
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH"]})

        # 第一次 until
        pit_data_1 = contract.until(as_of="20200101")
        assert len(pit_data_1["600000.SH"]) == 1

        # 第二次 until（累进扫描）
        pit_data_2 = contract.until(as_of="20200201")
        assert len(pit_data_2["600000.SH"]) == 2

        # 第三次 until
        pit_data_3 = contract.until(as_of="20200301")
        assert len(pit_data_3["600000.SH"]) == 3

    def test_until_time_format_conversion(self):
        """测试 until()：时间格式转换。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        # 单个 entity 时调用 load()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
        ]
        # 多个 entity 时调用 load_batch()
        mock_loader_instance.load_batch.return_value = {
            "600000.SH": [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}],
        }
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH"]})

        # 测试不同格式
        # YYYYMMDD
        pit_data_1 = contract.until(as_of="20200101")
        assert len(pit_data_1["600000.SH"]) == 1

        # 重置
        contract.reset_cursor()

        # YYYY-MM-DD
        pit_data_2 = contract.until(as_of="2020-01-01")
        assert len(pit_data_2["600000.SH"]) == 1

    def test_reset_cursor(self):
        """测试 reset_cursor()：重置 cursor 状态。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        # 单个 entity 时调用 load()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
            {"date": "20200201", "open": 11.0, "high": 11.0, "low": 11.0, "close": 11.0, "pre_close": 11.0, "volume": 1000},
        ]
        # 多个 entity 时调用 load_batch()
        mock_loader_instance.load_batch.return_value = {
            "600000.SH": [
                {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
                {"date": "20200201", "open": 11.0, "high": 11.0, "low": 11.0, "close": 11.0, "pre_close": 11.0, "volume": 1000},
            ],
        }
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH"]})

        # until 推进
        pit_data = contract.until(as_of="20200201")
        assert len(pit_data["600000.SH"]) == 2

        # reset_cursor
        contract.reset_cursor()

        # 再次 until（从头扫描）
        pit_data_2 = contract.until(as_of="20200101")
        assert len(pit_data_2["600000.SH"]) == 1

    def test_fill_in_data_initializes_cursor(self):
        """测试 fill_in_data()：自动初始化 cursor。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        # 单个 entity 时调用 load()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
        ]
        # 多个 entity 时调用 load_batch()
        mock_loader_instance.load_batch.return_value = {
            "600000.SH": [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}],
        }
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH"]})

        # 验证：cursor 状态已初始化
        assert hasattr(contract, "_cursor_states")
        assert len(contract._cursor_states) > 0


class TestBaseDataContractToDfAPI:
    """测试 BaseDataContract 的 to_df 和 clear API。"""

    def test_to_df_per_entity_scope(self):
        """测试 to_df()：per_entity scope 转换为 DataFrame。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load_batch.return_value = {
            "600000.SH": [
                {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
                {"date": "20200201", "open": 11.0, "high": 11.0, "low": 11.0, "close": 11.0, "pre_close": 11.0, "volume": 1000},
            ],
            "600001.SH": [
                {"date": "20200115", "open": 20.0, "high": 20.0, "low": 20.0, "close": 20.0, "pre_close": 20.0, "volume": 1000},
            ],
        }
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH", "600001.SH"]})

        # 转换为 DataFrame
        df = contract.to_df()

        # 验证
        import pandas as pd
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 3  # 总共 3 行数据
        assert "entity_id" in df.columns
        assert "date" in df.columns
        assert "close" in df.columns

    def test_to_df_global_scope_error(self):
        """测试 to_df()：global scope 应该抛出错误。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("trade.calendar")

        # Mock loader
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "is_open": True},
        ]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data()

        # global scope 应该抛出 ValueError
        with pytest.raises(ValueError, match="只对 per_entity scope 有效"):
            contract.to_df()

    def test_to_df_not_loaded_error(self):
        """测试 to_df()：未加载时应该抛出错误。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # 未加载，应该抛出 ValueError
        with pytest.raises(ValueError, match="未加载"):
            contract.to_df()

    def test_clear_releases_memory(self):
        """测试 clear()：清理数据释放内存。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader（单实体走 load → list[dict]）
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
        ]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH"]})

        # 验证数据已加载
        assert contract.is_loaded is True
        assert contract.data is not None
        assert contract.runtime_fingerprint is not None

        # 清理
        contract.clear()

        # 验证数据已清空
        assert contract.is_loaded is False
        assert contract.data is None
        assert contract.runtime_fingerprint is None

    def test_clear_clears_cursor_states(self):
        """测试 clear()：清理 cursor 状态（如果是时序 contract）。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        # 单个 entity 时调用 load()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
        ]
        # 多个 entity 时调用 load_batch()
        mock_loader_instance.load_batch.return_value = {
            "600000.SH": [{"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000}],
        }
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH"]})

        # until 推进 cursor
        contract.until(as_of="20200101")

        # 验证 cursor 状态已初始化
        assert len(contract._cursor_states) > 0

        # 清理
        contract.clear()

        # 验证 cursor 状态已清空
        assert len(contract._cursor_states) == 0

    def test_clear_multiple_times(self):
        """测试 clear()：可以多次调用。"""
        issuer = ContractIssuer()
        issuer.discover()

        contract = issuer.get_contract("stock.kline.daily")

        # Mock loader（单实体走 load → list[dict]）
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000},
        ]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        # 加载
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH"]})

        # 清理多次
        contract.clear()
        contract.clear()
        contract.clear()

        # 验证状态仍然正确
        assert contract.is_loaded is False
        assert contract.data is None


class TestSaveAndValidatePayload:
    """流通写回：save / save_batch / validate_payload。"""

    def test_fill_in_data_strips_entity_keys(self):
        issuer = ContractIssuer()
        issuer.discover()
        contract = issuer.get_contract("stock.kline.daily")
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.load.return_value = [
            {"date": "20200101", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "pre_close": 9.5, "volume": 1000, "stock_id": "600000.SH", "id": "600000.SH"},
        ]
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class
        contract.fill_in_data(runtime={"entity_ids": ["600000.SH"]})
        row = contract.data["600000.SH"][0]
        assert "stock_id" not in row
        assert "id" not in row
        assert row["date"] == "20200101"

    def test_system_loader_save_not_implemented(self):
        issuer = ContractIssuer()
        issuer.discover()
        contract = issuer.get_contract("stock.list")
        contract.meta.unique_keys = ["id"]
        contract.meta.schema = {
            "fields": [
                {
                    "name": "id",
                    "type": "varchar",
                    "isRequired": True,
                    "nullable": False,
                }
            ]
        }
        with pytest.raises(NotImplementedError, match="save"):
            contract.save([{"id": "x"}])

    def test_save_validates_and_calls_loader(self):
        issuer = ContractIssuer()
        issuer.discover()
        contract = issuer.get_contract("stock.list")
        contract.meta.unique_keys = ["id"]
        contract.meta.schema = {
            "fields": [
                {
                    "name": "id",
                    "type": "varchar",
                    "isRequired": True,
                    "nullable": False,
                }
            ]
        }
        contract.meta.saver = {"kind": "memory"}

        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_instance = Mock()
        mock_loader_instance.save.return_value = {"ok": True}
        mock_loader_class.return_value = mock_loader_instance
        contract.meta.loader = mock_loader_class

        rows = [{"id": "a", "extra": 1}]
        out = contract.save(rows)
        assert out == {"ok": True}
        mock_loader_instance.save.assert_called_once()
        args, _kwargs = mock_loader_instance.save.call_args
        assert args[0] == rows
        assert args[1].get("saver") == {"kind": "memory"}

    def test_save_rejects_missing_required_field(self):
        issuer = ContractIssuer()
        issuer.discover()
        contract = issuer.get_contract("stock.list")
        contract.meta.unique_keys = ["id"]
        contract.meta.schema = {
            "fields": [
                {
                    "name": "id",
                    "type": "varchar",
                    "isRequired": True,
                    "nullable": False,
                }
            ]
        }
        mock_loader_class = Mock(spec=BaseDataContractLoader)
        mock_loader_class.return_value = Mock()
        contract.meta.loader = mock_loader_class
        with pytest.raises(Exception, match="必填字段|unique_keys"):
            contract.save([{"value": 1}])

    def test_validate_payload_extra_fields_ok(self):
        issuer = ContractIssuer()
        issuer.discover()
        contract = issuer.get_contract("stock.list")
        contract.meta.unique_keys = ["id"]
        contract.meta.schema = {
            "fields": [
                {
                    "name": "id",
                    "type": "varchar",
                    "isRequired": True,
                    "nullable": False,
                }
            ]
        }
        contract.validate_payload([{"id": "1", "anything": True}])
