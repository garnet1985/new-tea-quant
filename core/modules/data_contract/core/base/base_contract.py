"""DataContract 基类定义（meta/runtime/specific 三层结构）。"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import Dict, Any, Type, Optional, List, Mapping

from .base_key_contract import BaseContract

logger = logging.getLogger(__name__)


class ContractType:
    """Contract type enum."""
    TIME_SERIES = "time_series"
    NON_TIME_SERIES = "non_time_series"


class ContractScope:
    """Contract scope enum."""
    GLOBAL = "global"
    PER_ENTITY = "per_entity"


@dataclass
class ContractMeta:
    """Contract metadata（静态信息）。"""
    key: str  # 唯一标识符（如 'stock.kline.daily')
    type: str  # 'time_series' or 'non_time_series'
    scope: str  # 'global' or 'per_entity'
    display_name: str = ""  # 显示名称
    description: str = ""  # 描述
    unique_keys: List[str] = field(default_factory=list)  # 分区内/行级唯一键（禁止含实体身份字段）
    contract: Optional[Type[BaseContract]] = None  # DATA_KEY 契约实现类
    # per_entity 必填：实体所属 GLOBAL list 的 data_key（如 stock.list）
    list_data_key: str = ""
    # PER_ENTITY：行内要剥掉的实体身份字段（如 stock_id / id / entity_id）
    entity_keys: List[str] = field(default_factory=list)
    # 流通契约：松散 schema（tables 同构 fields）；可选 saver 静态配置；时序时间字段名
    schema: Optional[Dict[str, Any]] = None
    saver: Optional[Dict[str, Any]] = None
    base_time_field: str = ""

    @classmethod
    def from_dict(cls, meta: Dict[str, Any]) -> ContractMeta:
        """从字典创建 ContractMeta 实例。"""
        schema = meta.get("schema")
        if schema is not None and not isinstance(schema, dict):
            raise ValueError("meta.schema 必须是 dict（含 fields 列表）或省略")
        saver = meta.get("saver")
        if saver is not None and not isinstance(saver, dict):
            raise ValueError("meta.saver 必须是 dict 或省略")
        uk = meta.get("unique_keys", [])
        if uk is None:
            uk = []
        if not isinstance(uk, list):
            raise ValueError("meta.unique_keys 必须是 list")
        ek = meta.get("entity_keys", [])
        if ek is None:
            ek = []
        if not isinstance(ek, list):
            raise ValueError("meta.entity_keys 必须是 list")
        unique_keys = [str(x).strip() for x in uk if str(x).strip()]
        entity_keys = [str(x).strip() for x in ek if str(x).strip()]
        overlap = sorted(set(unique_keys) & set(entity_keys))
        if overlap:
            raise ValueError(
                f"meta.unique_keys 与 meta.entity_keys 不得重叠: {overlap}"
            )
        return cls(
            key=meta.get("key", ""),
            type=meta.get("type", ContractType.TIME_SERIES),
            scope=meta.get("scope", ContractScope.PER_ENTITY),
            display_name=meta.get("display_name", ""),
            description=meta.get("description", ""),
            unique_keys=unique_keys,
            contract=meta.get("contract"),
            list_data_key=str(meta.get("list_data_key") or "").strip(),
            entity_keys=entity_keys,
            schema=schema,
            saver=saver,
            base_time_field=str(meta.get("base_time_field") or "").strip(),
        )


@dataclass
class ContractRuntime:
    """Contract runtime metadata（动态信息）。"""
    # 基础 runtime 字段
    start_time: Optional[str] = None  # 起始时间
    end_time: Optional[str] = None  # 结束时间
    entity_ids: Optional[List[str]] = None  # Entity IDs

    # 可选字段（根据 type/scope 不同）
    base_time_field: Optional[str] = None  # 数据中时间字段名（如 "date"）
    time_format: Optional[str] = None  # 时间格式（如 "YYYYMMDD")

    # 季度数据特有字段
    start_quarter: Optional[str] = None  # 起始季度（如 "2020Q1")
    end_quarter: Optional[str] = None  # 结束季度（如 "2020Q4")

    @classmethod
    def from_dict(cls, runtime: Dict[str, Any]) -> ContractRuntime:
        """从字典创建 ContractRuntime 实例（支持动态字段）。"""
        # 动态创建 dataclass 子类（包含额外字段）
        if not runtime:
            return cls()

        # 基础字段
        base_fields = {
            "start_time": runtime.get("start_time"),
            "end_time": runtime.get("end_time"),
            "entity_ids": runtime.get("entity_ids"),
            "base_time_field": runtime.get("base_time_field"),
            "time_format": runtime.get("time_format"),
            "start_quarter": runtime.get("start_quarter"),
            "end_quarter": runtime.get("end_quarter"),
        }

        # 额外字段（如 amount、direction）
        extra_fields = {}
        known_fields = set(base_fields.keys())
        for key, value in runtime.items():
            if key not in known_fields:
                extra_fields[key] = value

        if extra_fields:
            # 动态创建包含额外字段的 dataclass（使用 Any 类型注解）
            # 动态字段写进 __annotations__，dataclass 才能识别
            annotations = {key: Any for key in extra_fields}
            extra_attrs = {
                "__annotations__": annotations,
                **{key: field(default=value) for key, value in extra_fields.items()}
            }
            runtime_cls = dataclass(type(
                "DynamicContractRuntime",
                (cls,),
                extra_attrs
            ))
            return runtime_cls(**base_fields)

        return cls(**base_fields)


@dataclass
class ContractSpecific:
    """Contract-specific metadata（特有字段，可选）。"""
    # 子类定义特有字段
    # 如果没有特有字段，使用默认空实例
    pass

    @classmethod
    def from_dict(cls, specific: Dict[str, Any]) -> ContractSpecific:
        """从字典创建 ContractSpecific 实例。"""
        if not specific:
            return cls()

        # dataclass 动态字段必须带类型注解，否则 TypeError
        namespace: Dict[str, Any] = {
            "__annotations__": {
                key: (type(value) if value is not None else Any)
                for key, value in specific.items()
            }
        }
        for key, value in specific.items():
            if isinstance(value, (list, dict)):
                namespace[key] = field(default_factory=lambda v=value: v)
            else:
                namespace[key] = field(default=value)

        specific_cls = dataclass(
            type("DynamicContractSpecific", (cls,), namespace)
        )
        return specific_cls(**specific)


@dataclass
class BaseDataContract:
    """DataContract 基类（meta/runtime/specific 三层结构）。"""

    meta: ContractMeta  # 静态信息
    runtime: ContractRuntime  # 动态信息
    specific: ContractSpecific  # 特有字段

    # identity
    contract_id: Optional[str] = None  # Contract ID（唯一标识符）

    # status
    data: Optional[Any] = None  # 数据缓存
    runtime_fingerprint: Optional[str] = None  # Runtime fingerprint（由 runtime 决定）
    is_loaded: bool = False  # 是否加载（data 是否有值）
    is_runtime_updated: bool = False  # runtime 是否更新（用于 fingerprint 验证）
    is_customized: bool = False  # 是否为用户自定义（系统=False，用户=True）

    def __init__(self, declaration: dict):
        """初始化 DataKey 实例。

        Args:
            declaration: 用户声明（包含 meta/specific，runtime 可选）
        """
        self.validate_declaration(declaration)
        self.meta = ContractMeta.from_dict(declaration.get("meta", {}))
        # runtime 可选（运行时注入）
        self.runtime = ContractRuntime.from_dict(declaration.get("runtime", {})) if "runtime" in declaration else ContractRuntime()
        # specific 可选（默认空实例）
        self.specific = ContractSpecific.from_dict(declaration.get("specific", {})) if declaration.get("specific") else ContractSpecific()
        
        # 生成 contract_id（基于 key + uuid，可选）
        if not self.contract_id:
            self.contract_id = f"{self.meta.key}_{uuid.uuid4().hex[:8]}"

    def validate_declaration(self, declaration: dict) -> bool:
        """检查 DataKey 完整性（是否包含所有必填字段）。

        Returns:
            True 如果完整

        Raises:
            ValueError: 如果缺少必填字段
        """
        if "meta" not in declaration:
            raise ValueError("declaration 缺少 'meta' 字段")
        
        meta = declaration["meta"]
        if "key" not in meta:
            raise ValueError("meta 缺少 'key' 字段")

        # 验证 meta
        self._validate_meta(meta)

        return True

    def add_runtime(self, runtime: dict) -> 'BaseDataContract':
        """添加运行时信息（支持链式调用，标记 runtime 已更新）。

        Args:
            runtime: 运行时信息字典

        Returns:
            self（支持链式调用）

        示例：
            contract.add_runtime({...}).fill_in_data()
        """
        self.runtime = ContractRuntime.from_dict(runtime)
        self._validate_runtime(runtime)
        
        # 标记 runtime 已更新（用于 fingerprint 验证）
        self.is_runtime_updated = True
        
        return self

    def is_global(self) -> bool:
        """检查 DataKey 是否为 GLOBAL scope。"""
        return self.meta.scope == ContractScope.GLOBAL

    def is_time_series(self) -> bool:
        """检查 DataKey 是否为 TIME_SERIES 类型。"""
        return self.meta.type == ContractType.TIME_SERIES

    def _calculate_runtime_fingerprint(self) -> str:
        """计算 runtime fingerprint（由整个 runtime 决定）。

        Returns:
            str: SHA256 fingerprint

        设计理念：
        - Fingerprint 由 runtime 决定（包含所有 runtime 字段）
        - 不包含 specific（specific 是静态声明，不影响缓存）
        """
        import hashlib
        import json

        # 提取 runtime 的所有字段
        runtime_data = {}
        for key, value in vars(self.runtime).items():
            # 过滤掉内部字段（如 __dict__, __weakref__ 等）
            if not key.startswith('_'):
                runtime_data[key] = value

        # 序列化并计算 SHA256
        fingerprint_str = json.dumps(runtime_data, sort_keys=True)
        return hashlib.sha256(fingerprint_str.encode()).hexdigest()

    def _is_global_from_dict(self, meta: dict) -> bool:
        """从 meta dict 判断是否为 GLOBAL scope。"""
        return meta.get("scope") == ContractScope.GLOBAL

    def _is_time_series_from_dict(self, meta: dict) -> bool:
        """从 meta dict 判断是否为 TIME_SERIES 类型。"""
        return meta.get("type") == ContractType.TIME_SERIES

    def _validate_meta(self, meta: dict) -> None:
        """验证 ContractMeta 字段。"""
        if not meta.get("key"):
            raise ValueError("meta.key 不能为空")
        
        if meta.get("type") not in [ContractType.TIME_SERIES, ContractType.NON_TIME_SERIES]:
            raise ValueError(f"meta.type 必须是 '{ContractType.TIME_SERIES}' 或 '{ContractType.NON_TIME_SERIES}'")
        
        if meta.get("scope") not in [ContractScope.GLOBAL, ContractScope.PER_ENTITY]:
            raise ValueError(f"meta.scope 必须是 '{ContractScope.GLOBAL}' 或 '{ContractScope.PER_ENTITY}'")

        uk = meta.get("unique_keys") or []
        if not isinstance(uk, list) or not [x for x in uk if str(x).strip()]:
            raise ValueError("meta.unique_keys 必须为非空 list")
        if meta.get("type") == ContractType.TIME_SERIES:
            if not str(meta.get("base_time_field") or "").strip():
                raise ValueError("meta.type=time_series 时必须提供 meta.base_time_field")
        if meta.get("scope") == ContractScope.PER_ENTITY:
            ek = meta.get("entity_keys") or []
            if not isinstance(ek, list) or not [x for x in ek if str(x).strip()]:
                raise ValueError(
                    "meta.scope=per_entity 时必须提供非空 meta.entity_keys"
                    "（行内剥掉的实体身份字段）"
                )

    def _validate_runtime(self, runtime: dict) -> None:
        """验证 ContractRuntime 字段。"""
        # Runtime 必须包含必要信息才能加载
        # Per entity scope：必须有 entity_ids
        if self.meta.scope == ContractScope.PER_ENTITY:
            if not runtime.get("entity_ids"):
                raise ValueError(f"Per entity contract {self.meta.key} 的 runtime 必须包含 entity_ids")
        
        # Time series：可以验证 start_time/end_time（可选）
        # 其他 runtime 参数（amount、direction 等）可选

    def get_entity_ids(self) -> Optional[List[str]]:
        """获取所有实体 ID。"""
        return self.runtime.entity_ids

    def get_entity_data(self, entity_id: str) -> Optional[Any]:
        """根据实体 ID 获取实体数据。

        Args:
            entity_id: Entity ID

        Returns:
            Entity 数据（如果是 per_entity scope 且 data 是 dict）
            或全部数据（如果是 global scope）
        """
        if self.is_global():
            # Global scope：返回相同数据
            return self.data
        
        # Per entity scope：从 dict 中获取
        if isinstance(self.data, dict):
            return self.data.get(entity_id)
        
        return None

    def get_entities_data(self) -> Optional[Mapping[str, Any]]:
        """获取所有实体数据。

        Returns:
            Dict[entity_id, data]（如果是 per_entity scope）
            或全部数据（如果是 global scope）
        """
        if self.is_global():
            # Global scope：返回相同数据
            if self.data is None:
                return None
            # 返回 dict（每个 entity_id 映射到相同数据）
            entity_ids = self.runtime.entity_ids or []
            return {entity_id: self.data for entity_id in entity_ids}
        
        # Per entity scope：返回 dict
        if isinstance(self.data, dict):
            return self.data
        
        return None

    def to_df(self) -> Optional[Any]:
        """将 per_entity 数据转换为 DataFrame（如果可用）。

        Returns:
            DataFrame（per_entity scope 时，将所有 entity 数据合并）
            None（如果 global scope 或数据未加载）

        Raises:
            ImportError: 如果 pandas 未安装

        注意：
            - 只对 per_entity scope 有效
            - 需要安装 pandas
            - 将所有 entity 的数据合并成一个 DataFrame
            - 会添加 entity_id 列用于区分不同 entity

        示例：
            contract = issuer.get_contract("stock.kline.daily")
            contract.fill_in_data(runtime={"entity_ids": ["600000.SH", "600001.SH"]})

            # 转换为 DataFrame
            df = contract.to_df()
            # df 包含所有 entity 的数据，带有 entity_id 列
        """
        # 检查是否为 per_entity scope
        if self.is_global():
            raise ValueError(f"to_df() 只对 per_entity scope 有效，当前 contract {self.meta.key} 是 global scope")

        # 检查数据是否已加载
        if not self.is_loaded or self.data is None:
            raise ValueError(f"Contract {self.meta.key} 未加载，请先调用 fill_in_data()")

        # 检查 pandas 是否可用
        try:
            import pandas as pd
        except ImportError as e:
            raise ImportError("pandas 未安装，无法使用 to_df()。请安装 pandas：pip install pandas") from e

        # 检查 data 是否为 dict（per_entity scope 的标准格式）
        if not isinstance(self.data, dict):
            raise ValueError(f"per_entity contract 的 data 应为 dict，当前类型：{type(self.data)}")

        # 合并所有 entity 的数据
        all_rows = []
        for entity_id, entity_data in self.data.items():
            if entity_data is None:
                continue

            # 检查 entity_data 是否为列表
            if isinstance(entity_data, list):
                # 为每行数据添加 entity_id
                for row in entity_data:
                    if isinstance(row, dict):
                        row_copy = row.copy()
                        row_copy['entity_id'] = entity_id
                        all_rows.append(row_copy)
            else:
                # 如果是 DataFrame，直接添加 entity_id 列
                if isinstance(entity_data, pd.DataFrame):
                    df_copy = entity_data.copy()
                    df_copy['entity_id'] = entity_id
                    all_rows.append(df_copy)

        # 合并成 DataFrame
        if not all_rows:
            return pd.DataFrame()

        # 如果所有元素都是 DataFrame，使用 pd.concat
        if all(isinstance(item, pd.DataFrame) for item in all_rows):
            return pd.concat(all_rows, ignore_index=True)

        # 否则从列表创建 DataFrame
        return pd.DataFrame(all_rows)

    def clear(self) -> None:
        """清理数据释放内存。

        清空：
        - self.data（数据缓存）
        - self.is_loaded（加载状态）
        - self.runtime_fingerprint（缓存标识）
        - _cursor_states（cursor 状态，如果是时序 contract）

        示例：
            contract = issuer.get_contract("stock.kline.daily")
            contract.fill_in_data(runtime={...})

            # 清理数据释放内存
            contract.clear()

            # contract.data = None
            # contract.is_loaded = False
            # cursor 状态已清空
        """
        # 清理数据
        self.data = None
        self.is_loaded = False
        self.runtime_fingerprint = None
        self.is_runtime_updated = False

        # 清理 cursor 状态（如果是时序 contract）
        if hasattr(self, '_cursor_states'):
            self._cursor_states.clear()

    def _schema_fields(self) -> Optional[List[Dict[str, Any]]]:
        schema = self.meta.schema
        if not isinstance(schema, dict):
            return None
        fields = schema.get("fields")
        if fields is None:
            return None
        if not isinstance(fields, list):
            raise ValueError(f"Contract {self.meta.key} meta.schema.fields 必须是 list")
        return fields

    def _validate_rows(self, rows: Any) -> None:
        """Validate one partition of row dicts (loose schema + unique_keys)."""
        from core.infra.db.contracts import validate_row_dicts

        uk = list(self.meta.unique_keys or [])
        if not uk:
            raise ValueError(
                f"Contract {self.meta.key} meta.unique_keys 为空；"
                "流通契约要求非空唯一键"
            )
        fields = self._schema_fields()
        validate_row_dicts(fields, rows, unique_keys=uk)

        if self.is_time_series():
            time_field = self.meta.base_time_field
            if not time_field:
                raise ValueError(
                    f"Contract {self.meta.key} TIME_SERIES 缺少 meta.base_time_field"
                )
            for idx, row in enumerate(rows):
                if not isinstance(row, Mapping):
                    continue
                if time_field not in row:
                    raise ValueError(
                        f"Contract {self.meta.key} rows[{idx}] 缺少 "
                        f"base_time_field={time_field!r}"
                    )

    def _strip_entity_keys(self, data: Any) -> Any:
        """PER_ENTITY：剥掉行内实体身份字段（0.x 硬切，不保留兼容）。"""
        if self.is_global():
            return data
        drop = set(self.meta.entity_keys or [])
        if not drop or not isinstance(data, dict):
            return data
        out: Dict[str, Any] = {}
        for entity_id, rows in data.items():
            if not isinstance(rows, list):
                out[entity_id] = rows
                continue
            cleaned: List[Any] = []
            for row in rows:
                if isinstance(row, Mapping):
                    cleaned.append({k: v for k, v in row.items() if k not in drop})
                else:
                    cleaned.append(row)
            out[entity_id] = cleaned
        return out

    def _validate_payload_shell(self, data: Any) -> None:
        """Structure-only check (GLOBAL list / PER_ENTITY dict of lists)."""
        if self.is_global():
            if not isinstance(data, list):
                raise ValueError(
                    f"Contract {self.meta.key} GLOBAL payload 须为 list[dict]，"
                    f"当前: {type(data).__name__}"
                )
            return

        if not isinstance(data, dict):
            raise ValueError(
                f"Contract {self.meta.key} PER_ENTITY payload 须为 "
                f"dict[entity_id, list[dict]]，当前: {type(data).__name__}"
            )
        for entity_id, rows in data.items():
            if not isinstance(rows, list):
                raise ValueError(
                    f"Contract {self.meta.key} entity {entity_id!r} 的值须为 list[dict]，"
                    f"当前: {type(rows).__name__}"
                )

    def validate_payload(self, data: Any) -> None:
        """Validate canonical payload at the contract boundary.

        - GLOBAL: ``list[dict]``
        - PER_ENTITY: ``dict[entity_id, list[dict]]``

        """
        self._validate_payload_shell(data)
        if self.is_global():
            self._validate_rows(data)
            return
        for _entity_id, rows in data.items():
            self._validate_rows(rows)

    def _save_call_params(self, extra: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        params = self._build_params()
        if extra:
            params.update(dict(extra))
        if self.meta.saver is not None:
            params["saver"] = self.meta.saver
        return params

    def save(self, data: Any, **params: Any) -> Any:
        """Upsert one payload — mirrors ``load`` (GLOBAL list / PER_ENTITY single entity).

        Does not refresh ``self.data``. Does not delete rows absent from ``data``.
        """
        if self.meta.contract is None:
            raise ValueError(f"Contract {self.meta.key} 没有定义 contract")
        call_params = self._save_call_params(params)
        impl = self.meta.contract()

        if self.is_global():
            self.validate_payload(data)
            return impl.save(data, call_params)

        entity_id = call_params.get("entity_id") or call_params.get("stock_id")
        if entity_id is None or not str(entity_id).strip():
            raise ValueError(
                f"Per entity contract {self.meta.key} 的 save() 需要 params.entity_id"
            )
        entity_id = str(entity_id).strip()
        call_params["entity_id"] = entity_id
        if not isinstance(data, list):
            raise ValueError(
                f"Per entity contract {self.meta.key} 的 save() 期望 list[dict] "
                f"（单实体），当前: {type(data).__name__}"
            )
        drop = set(self.meta.entity_keys or [])
        if drop:
            data = [
                {k: v for k, v in row.items() if k not in drop}
                if isinstance(row, Mapping)
                else row
                for row in data
            ]
        self._validate_rows(data)
        return impl.save(data, call_params)

    def save_batch(self, data_by_entity: Any, **params: Any) -> Any:
        """Upsert PER_ENTITY map — mirrors ``load_batch``."""
        if self.meta.contract is None:
            raise ValueError(f"Contract {self.meta.key} 没有定义 contract")
        if self.is_global():
            raise ValueError(
                f"Contract {self.meta.key} 为 GLOBAL，请使用 save() 而非 save_batch()"
            )
        data_by_entity = self._strip_entity_keys(data_by_entity)
        self.validate_payload(data_by_entity)
        call_params = self._save_call_params(params)
        return self.meta.contract().save_batch(data_by_entity, call_params)

    def fill_in_data(self, runtime: Optional[dict] = None, force_reload: bool = False) -> 'BaseDataContract':
        """自动填充数据（根据 entity 数量选择加载方式，管理 runtime_fingerprint）。

        Args:
            runtime: 运行时信息（可选，如果提供则自动注入）
            force_reload: 是否强制重新加载（忽略 fingerprint）

        前提：
        - 必须有 runtime 信息（通过 add_runtime、declaration 或 runtime 参数提供）

        逻辑：
        - 如果提供了 runtime，标记 runtime 已更新
        - 只在 runtime 更新时才验证 fingerprint（已加载 + runtime 更新）
        - 如果 fingerprint 未变，直接返回（使用 cache）
        - 否则重新加载：
          - Global scope：调用 contract.load()
          - Per entity scope：
            - 单个 entity：调用 contract.load()
            - 多个 entity：调用 contract.load_batch()
        - 将数据存入 self.data，更新 runtime_fingerprint

        示例：
            # 方式1：链式调用
            contract.add_runtime({...}).fill_in_data()

            # 方式2：直接传参数
            contract.fill_in_data(runtime={...})
        """
        import logging
        logger = logging.getLogger(__name__)

        # 如果提供了 runtime 参数，先注入并标记 runtime 已更新
        if runtime is not None:
            self.add_runtime(runtime)

        # 检查 runtime 信息
        if self.meta.contract is None:
            raise ValueError(f"Contract {self.meta.key} 没有定义 contract")

        # Per entity scope：必须有 entity_ids
        if not self.is_global():
            entity_ids = self.get_entity_ids()
            if not entity_ids:
                raise ValueError(f"Per entity contract {self.meta.key} 需要 runtime.entity_ids（请调用 add_runtime 或提供 runtime 参数）")

        # Fingerprint 验证逻辑：只在已加载 + runtime 更新时才验证
        if not force_reload:
            # 如果未加载，直接加载（不验证 fingerprint）
            if not self.is_loaded:
                # 加载逻辑（下面）
                pass
            # 如果已加载但 runtime 未更新，直接返回（使用 cache）
            elif not self.is_runtime_updated:
                logger.debug(f"使用缓存数据: {self.meta.key}（runtime 未更新）")
                return
            # 如果已加载 + runtime 更新，验证 fingerprint
            else:
                # 计算 fingerprint 并验证
                current_fingerprint = self._calculate_runtime_fingerprint()

                # 如果 fingerprint 未变，直接返回（使用 cache）
                if self.runtime_fingerprint == current_fingerprint:
                    logger.debug(f"使用缓存数据: {self.meta.key}（fingerprint 未变）")
                    self.is_runtime_updated = False  # 标记 runtime 已验证
                    return

                # 如果 fingerprint 已变，需要刷新
                logger.debug(f"刷新数据: {self.meta.key}（fingerprint 已变）")

        # 构建 params（从 specific + runtime）
        params = self._build_params()

        # 根据 scope 和 entity_ids 决定调用方式
        if self.is_global():
            # Global scope：调用 contract.load()
            self.data = self.meta.contract().load(params)
        else:
            # Per entity scope：根据 entity_ids 数量决定
            entity_ids = self.get_entity_ids()

            if len(entity_ids) == 1:
                # 单个 entity：调用 contract.load()，然后包装为 dict
                params["entity_id"] = entity_ids[0]
                single_entity_data = self.meta.contract().load(params)
                # 包装为 dict[entity_id: data]（统一格式）
                self.data = {entity_ids[0]: single_entity_data}
            else:
                # 多个 entity：调用 contract.load_batch()
                self.data = self.meta.contract().load_batch(entity_ids, params)

        self.data = self._strip_entity_keys(self.data)
        try:
            self.validate_payload(self.data)
        except Exception:
            self.data = None
            raise

        # 标记已加载，更新 runtime_fingerprint
        self.is_loaded = True
        self.is_runtime_updated = False  # 标记 runtime 已验证
        self.runtime_fingerprint = self._calculate_runtime_fingerprint()

    def get_data(self) -> Any:
        """获取数据（统一API）。

        Returns:
            Contract 数据（格式根据 scope 不同）：
            - Global scope: 原始数据（如 List[Dict])
            - Per entity scope: Dict[entity_id: data]

        Raises:
            ValueError: 如果数据未加载

        使用示例：
            contract = ContractIssuer.issue("stock.list", fill_in_data=True)
            stock_list = contract.get_data()  # List[Dict]
            
            contract = ContractIssuer.issue("stock.kline.daily", runtime={...}, fill_in_data=True)
            kline_data = contract.get_data()  # Dict[entity_id: kline_data]
        """
        if not self.is_loaded or self.data is None:
            raise ValueError(f"Contract {self.meta.key} 数据未加载，请先调用 fill_in_data()")
        
        return self.data

    def _build_params(self) -> Dict[str, Any]:
        """构建 contract params（从 specific + runtime）。

        Returns:
            Params 字典
        """
        params = {}

        # Specific 字段（动态获取）
        for key, value in self.specific.__dict__.items():
            if not key.startswith("_"):
                params[key] = value

        # Runtime 基础字段（映射 contract 参数）
        if self.runtime.start_time is not None:
            params["start"] = self.runtime.start_time
        if self.runtime.end_time is not None:
            params["end"] = self.runtime.end_time
        if self.runtime.start_quarter is not None:
            params["start_quarter"] = self.runtime.start_quarter
        if self.runtime.end_quarter is not None:
            params["end_quarter"] = self.runtime.end_quarter

        # Runtime 动态字段（如 amount、direction）
        # 获取所有 runtime 字段，排除基础字段
        base_runtime_fields = {
            "start_time", "end_time", "entity_ids",
            "base_time_field", "time_format",
            "start_quarter", "end_quarter"
        }
        for key, value in self.runtime.__dict__.items():
            if not key.startswith("_") and key not in base_runtime_fields:
                # 动态字段直接传递给 contract
                params[key] = value

        return params

__all__ = ['BaseDataContract', 'ContractType', 'ContractScope', 'ContractMeta', 'ContractRuntime', 'ContractSpecific']