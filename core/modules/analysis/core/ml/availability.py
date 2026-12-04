"""XGBoost / SHAP 是选装依赖。导入失败时跳过 ML，而不是中断。"""
from __future__ import annotations

from typing import List

from core.modules.analysis.constants.ml_packages import ML_OPTIONAL_PACKAGES


def missing_ml_packages() -> List[str]:
    """返回未能导入的包名。缺库、动态库加载失败都算未安装。"""
    missing: List[str] = []
    for name in ML_OPTIONAL_PACKAGES:
        try:
            __import__(name)
        except Exception:
            missing.append(name)
    return missing


__all__ = ["missing_ml_packages"]
