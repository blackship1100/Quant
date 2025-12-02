#!/usr/bin/env python3
"""
Bias_v4因子 - 典型价格bias
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Bias_v4Factor(BaseFactor):
    """
    Bias_v4因子
    
    原始公式:
    ts = (high + low + close) / 3
    ma = MA(ts, n)
    factor = ts / ma - 1
    
    实现说明:
    使用典型价格(HLC/3)计算bias
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close
        
        if symbol not in self._states:
            self._states[symbol] = {
                'ts_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        # 计算典型价格
        ts = (high + low + close) / 3
        state['ts_buffer'].append(ts)
        
        if len(state['ts_buffer']) < self.period:
            return None
        
        # 计算MA
        ma = sum(state['ts_buffer']) / self.period
        
        if ma == 0:
            return None
        
        # 计算因子
        factor = ts / ma - 1
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
