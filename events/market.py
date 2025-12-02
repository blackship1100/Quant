#!/usr/bin/env python3
"""
市场事件 - 市场数据和因子相关
"""

from typing import Optional, Dict
from .base import MarketEvent


# L2层：功能分类
class MarketDataEvent(MarketEvent):
    """市场数据事件"""
    
    def __init__(self, symbol: str, exchange: str, market: str,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.symbol = symbol
        self.exchange = exchange  # SSE, SZSE, HKEX, NYSE, BINANCE
        self.market = market      # A, HK, US, CRYPTO


class FactorEvent(MarketEvent):
    """因子事件基类 - 纯数据事件"""
    
    def __init__(self, factor_name: str, factor_type: str,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(parent_id, timestamp)
        self.factor_name = factor_name  # RSI_14, MACD, PE_TTM
        self.factor_type = factor_type  # technical, fundamental, alternative


# L3层：具体实现
class KlineEvent(MarketDataEvent):
    """K线事件"""
    
    def __init__(self, symbol: str, exchange: str, market: str,
                 open: float, high: float, low: float, close: float, volume: int,
                 resolution: str = "1m", parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(symbol, exchange, market, parent_id, timestamp)
        self.open = open
        self.high = high
        self.low = low
        self.close = close
        self.volume = volume
        self.resolution = resolution  # 1m, 5m, 1h, 1d


class TickEvent(MarketDataEvent):
    """Tick事件"""
    
    def __init__(self, symbol: str, exchange: str, market: str,
                 price: float, volume: int,
                 bid: Optional[float] = None, ask: Optional[float] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(symbol, exchange, market, parent_id, timestamp)
        self.price = price
        self.volume = volume
        self.bid = bid
        self.ask = ask
    
    @property
    def spread(self) -> float:
        """价差"""
        return self.ask - self.bid if self.ask and self.bid else 0
    
    @property
    def mid_price(self) -> float:
        """中间价"""
        return (self.ask + self.bid) / 2 if self.ask and self.bid else self.price


class FactorUpdateEvent(FactorEvent):
    """单个因子更新事件 - 最常用"""
    
    def __init__(self, factor_name: str, factor_type: str,
                 symbol: str, value: float,
                 prev_value: Optional[float] = None,
                 meta: Optional[Dict] = None,
                 parent_id: Optional[str] = None, timestamp: Optional[int] = None):
        super().__init__(factor_name, factor_type, parent_id, timestamp)
        self.symbol = symbol
        self.value = value
        self.prev_value = prev_value  # 上次值，用于变化判断
        self.meta = meta or {}  # 额外信息：period, method, source等