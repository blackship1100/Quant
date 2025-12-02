#!/usr/bin/env python3
"""
MarketPl_v2因子 - 市场盈利因子改进版
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MarketPl_v2Factor(BaseFactor):
    """
    MarketPl_v2因子
    
    原始公式:
    quote_volume_ema = EWM(quote_volume, n)
    volume_ema = EWM(volume, n)
    cost = (open + low + close) / 3
    cost_ema = EWM(cost, n)
    avg_p = quote_volume / volume (if quote_volume > 0 else close.shift(1))
    avg_cost = quote_volume_ema / volume_ema (if low <= avg_p <= high else cost_ema)
    factor = close / avg_cost - 1
    
    实现说明:
    根据平均成交价位置选择不同的持仓成本计算方式
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        open_price = market_data.open
        high = market_data.high
        low = market_data.low
        close = market_data.close
        quote_volume = market_data.quote_volume
        volume = market_data.volume
        
        if symbol not in self._states:
            self._states[symbol] = {
                'quote_volume_ema': None,
                'volume_ema': None,
                'cost_ema': None,
                'prev_close': None
            }
        
        state = self._states[symbol]
        
        # 计算当前成本
        cost = (open_price + low + close) / 3
        
        # EWM平滑
        if state['quote_volume_ema'] is None:
            state['quote_volume_ema'] = quote_volume
            state['volume_ema'] = volume
            state['cost_ema'] = cost
        else:
            state['quote_volume_ema'] = self.alpha * quote_volume + (1 - self.alpha) * state['quote_volume_ema']
            state['volume_ema'] = self.alpha * volume + (1 - self.alpha) * state['volume_ema']
            state['cost_ema'] = self.alpha * cost + (1 - self.alpha) * state['cost_ema']
        
        # 计算平均成交价
        if quote_volume > 0 and volume > 0:
            avg_p = quote_volume / volume
        else:
            avg_p = state['prev_close'] if state['prev_close'] is not None else close
        
        # 根据avg_p位置选择成本计算方式
        if state['volume_ema'] > 0 and low <= avg_p <= high:
            avg_cost = state['quote_volume_ema'] / state['volume_ema']
        else:
            avg_cost = state['cost_ema']
        
        # 更新状态
        state['prev_close'] = close
        
        # 避免除零
        if avg_cost == 0:
            return None
        
        # 计算因子值
        factor = close / avg_cost - 1
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
