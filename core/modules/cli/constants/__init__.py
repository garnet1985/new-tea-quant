"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

COMPILATION_REQUIRED_PACKAGES = {
    "cffi": "传递依赖常见；须用预编译 wheel",
    "cython": "检查是否真的需要 Cython，很多情况可用纯 Python",
    "numpy": "通常有预编译版，但旧版本可能需要编译",
    "scipy": "同 numpy",
    "lxml": "通常有预编译版",
    "Pillow": "通常有预编译版",
    "Levenshtein": "使用 python-Levenshtein（预编译版）",
    "python-levenshtein": "已废弃，换用 Levenshtein 或 rapidfuzz",
    "rapidfuzz": "纯 Python + 可选 C 加速",
    "uvloop": "仅 Unix，Windows 不支持",
    "cryptography": "通常有预编译版",
    "curl-cffi": "akshare 传递依赖；须用预编译 wheel",
}

ONLY_BINARY_INSTALL = frozenset(
    {
        "numpy",
        "pandas",
        "duckdb",
        "psycopg2-binary",
        "cffi",
        "curl-cffi",
        "lxml",
        "mini-racer",
        "psutil",
        "Pillow",
        "cryptography",
        "scipy",
    }
)

__all__ = ["COMPILATION_REQUIRED_PACKAGES", "ONLY_BINARY_INSTALL"]