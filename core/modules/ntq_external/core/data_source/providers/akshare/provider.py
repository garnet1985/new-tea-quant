"""
AKShare Provider 实现

纯 API 封装，不包含业务逻辑

注意：
- 使用 stock_zh_a_hist_tx（腾讯财经），限流较宽松
- akshare 的 get_tx_start_year 在 qfq fallback 时误用 ["day"]，实际应为 ["qfqday"]，
  模块加载时 monkey-patch 修复
"""
import akshare as ak
from typing import Any, ClassVar, Dict, Optional

from core.modules.data_source.contracts import BaseProvider


def _patch_akshare_get_tx_start_year():
    """修复 akshare get_tx_start_year 在 qfq fallback 时 KeyError 'day' 的 bug。
    需 patch stock_hist_tx 模块（它 from import 了 get_tx_start_year，改源模块无效）。
    """
    try:
        import requests
        from akshare.utils import demjson

        def _patched(symbol: str = "sh000919") -> str:
            url = "https://web.ifzq.gtimg.cn/other/klineweb/klineWeb/weekTrends"
            params = {"code": symbol, "type": "qfq", "_var": "trend_qfq", "r": "0.3506048543943414"}
            r = requests.get(url, params=params)
            data_text = r.text
            if not demjson.decode(data_text[data_text.find("={") + 1:])["data"]:
                url = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
                params = {"_var": "kline_dayqfq", "param": f"{symbol},day,,,320,qfq", "r": "0.751892490072597"}
                r = requests.get(url, params=params)
                data_text = r.text
                data = demjson.decode(data_text[data_text.find("={") + 1:])["data"][symbol]
                day_key = "day" if "day" in data else "qfqday"
                return data[day_key][0][0]
            return demjson.decode(data_text[data_text.find("={") + 1:])["data"][0][0]

        import akshare.stock_feature.stock_hist_tx as hist_tx
        hist_tx.get_tx_start_year = _patched
    except Exception:
        pass


_patch_akshare_get_tx_start_year()


def _as_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _normalize_a_code(symbol: str) -> str:
    """统一成 6 位 A 股数字代码（给 spot / 个别接口）。"""
    s = str(symbol or "").strip()
    if not s:
        raise ValueError("symbol 为空")
    if "." in s:
        code, _market = s.split(".", 1)
        code = code.strip()
        if code.isdigit() and len(code) == 6:
            return code
        raise ValueError(f"无法解析 A 股代码: {symbol!r}")
    lower = s.lower()
    if lower.startswith(("sz", "sh", "bj")) and len(lower) >= 8:
        code = lower[2:8]
        if code.isdigit():
            return code
    if s.isdigit() and len(s) == 6:
        return s
    raise ValueError(
        f"get_spot_quote 需要 6 位 A 股代码或 000001.SZ / sz000001，收到: {symbol!r}"
    )


def _normalize_tx_symbol(symbol: str) -> str:
    """
    腾讯 K 线接口要求 sz000001 / sh600000，不接受 Tushare 的 000001.SZ。
    """
    s = str(symbol).strip()
    if not s or s == "id":
        raise ValueError(
            f"AKShare stock_zh_a_hist_tx 需要腾讯代码 (sz/sh/bj+6位)，收到: {symbol!r}"
        )
    if "." in s:
        code, market = s.split(".", 1)
        market = market.upper()
        if market == "SZ":
            return f"sz{code}"
        if market == "SH":
            return f"sh{code}"
        if market == "BJ":
            return f"bj{code}"
    lower = s.lower()
    if lower.startswith(("sz", "sh", "bj")) and len(lower) >= 8:
        return lower
    if s.isdigit() and len(s) == 6:
        if s.startswith("6"):
            return f"sh{s}"
        if s.startswith(("4", "8")):
            return f"bj{s}"
        return f"sz{s}"
    return lower


class AKShareProvider(BaseProvider):
    """
    AKShare 数据提供者

    adj_factor_event 前复权 SOT：stock_zh_a_hist_tx（腾讯财经，adjust=qfq）
    """

    provider_name = "akshare"
    requires_auth = False
    auth_type = None

    # 限流唯一配置源（与 TushareProvider.api_limits 约定一致）
    api_limits: ClassVar[Dict[str, int]] = {
        "get_qfq_kline": 80,
        "get_spot_quote": 40,
        "get_last_daily_close": 40,
    }

    default_rate_limit = 80

    def _initialize(self):
        """初始化（无需认证）"""
        pass

    def get_spot_quote(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        单标的 A 股准实时报价（东方财富盘口摘要，非 Level-2 终端）。

        AKShare API: stock_bid_ask_em
        """
        try:
            code = _normalize_a_code(symbol)
            frame = ak.stock_bid_ask_em(symbol=code)
            if frame is None or getattr(frame, "empty", True):
                raise ValueError(f"无报价数据: {code}")
            mapping: Dict[str, Any] = {}
            for _, row in frame.iterrows():
                key = str(row.iloc[0]).strip()
                if key:
                    mapping[key] = row.iloc[1]
            price = mapping.get("最新")
            if price is None:
                raise ValueError(f"报价缺「最新」字段: {code}")
            return {
                "symbol": code,
                "price": float(price),
                "change_pct": _as_float(mapping.get("涨幅")),
                "change": _as_float(mapping.get("涨跌")),
                "open": _as_float(mapping.get("今开")),
                "high": _as_float(mapping.get("最高")),
                "low": _as_float(mapping.get("最低")),
                "prev_close": _as_float(mapping.get("昨收")),
                "is_realtime": True,
                "source": "akshare/eastmoney_bid_ask",
                "delay_note": "准实时盘口摘要，可能有延迟；非交易所 Level-2。",
            }
        except Exception as e:
            raise self.handle_error(e, "get_spot_quote") from e

    def get_last_daily_close(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """最近日线收盘（**不是**盘中现价；仅作盘中源失败时的诚实降级）。"""
        try:
            code = _normalize_a_code(symbol)
            frame = ak.stock_zh_a_hist(
                symbol=code,
                period="daily",
                start_date="20200101",
                end_date="20501231",
                adjust="",
            )
            if frame is None or getattr(frame, "empty", True):
                raise ValueError(f"无日线: {code}")
            row = frame.iloc[-1]
            date = str(row.get("日期") or row.iloc[0])
            close = float(row.get("收盘"))
            return {
                "symbol": code,
                "price": close,
                "change_pct": _as_float(row.get("涨跌幅")),
                "change": _as_float(row.get("涨跌额")),
                "open": _as_float(row.get("开盘")),
                "high": _as_float(row.get("最高")),
                "low": _as_float(row.get("最低")),
                "prev_close": None,
                "trade_date": date,
                "is_realtime": False,
                "source": "akshare/daily_hist",
                "delay_note": "盘中源不可用；以下为最近日线收盘，不是此刻成交价。",
            }
        except Exception as e:
            raise self.handle_error(e, "get_last_daily_close") from e

    def get_qfq_kline(
        self,
        symbol: str,
        start_date: str | None = None,
        end_date: str | None = None,
        adjust: str = "qfq",
        **kwargs
    ):
        """
        获取前复权K线数据

        AKShare API: stock_zh_a_hist_tx（腾讯财经，限流较宽松）
        """
        try:
            tx_symbol = _normalize_tx_symbol(symbol)
            if not start_date or not end_date:
                raise ValueError(
                    "get_qfq_kline 需要 start_date/end_date (YYYYMMDD)，"
                    f"收到 start_date={start_date!r} end_date={end_date!r}"
                )
            return ak.stock_zh_a_hist_tx(
                symbol=tx_symbol,
                start_date=str(start_date).replace("-", ""),
                end_date=str(end_date).replace("-", ""),
                adjust=adjust,
            )
        except Exception as e:
            raise self.handle_error(e, "get_qfq_kline") from e
