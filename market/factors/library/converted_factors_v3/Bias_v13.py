#!/usr/bin/env python3
"""
Bias_v13因子 - 快慢均线偏离度的移动平均
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Bias_v13Factor(BaseFactor):
    """
    Bias_v13因子
    
    原始公式:
    ma = MA(close, n)
    mafast = MA(close, n/2)
    bias = mafast / ma - 1
    factor = MA(bias, n)
    
    实现说明:
    快慢均线偏离度的移动平均
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period_half = max(1, int(period / 2))
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        
        if symbol not in self._states:
            self._states[symbol] = {
                'close_buffer': deque(maxlen=self.period),
                'close_buffer_fast': deque(maxlen=self.period_half),
                'bias_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        state['close_buffer'].append(close)
        state['close_buffer_fast'].append(close)
        
        if len(state['close_buffer']) < self.period or len(state['close_buffer_fast']) < self.period_half:
            return None
        
        # 计算MA
        ma = sum(state['close_buffer']) / self.period
        mafast = sum(state['close_buffer_fast']) / self.period_half
        
        if ma == 0:
            return None
        
        # 计算bias
        bias = mafast / ma - 1
        state['bias_buffer'].append(bias)
        
        if len(state['bias_buffer']) < self.period:
            return None
        
        # 计算bias的MA
        factor = sum(state['bias_buffer']) / self.period
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
