#!/usr/bin/env python3
"""
Bias_v1因子 - 基础bias的移动平均
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Bias_v1Factor(BaseFactor):
    """
    Bias_v1因子
    
    原始公式:
    ma = MA(close, n)
    bias = close / ma - 1
    factor = MA(bias, n)
    
    实现说明:
    基础bias指标的移动平均
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        
        if symbol not in self._states:
            self._states[symbol] = {
                'close_buffer': deque(maxlen=self.period),
                'bias_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        state['close_buffer'].append(close)
        
        if len(state['close_buffer']) < self.period:
            return None
        
        # 计算MA
        ma = sum(state['close_buffer']) / self.period
        
        if ma == 0:
            return None
        
        # 计算bias
        bias = close / ma - 1
        state['bias_buffer'].append(bias)
        
        if len(state['bias_buffer']) < self.period:
            return None
        
        # 计算bias的MA
        factor = sum(state['bias_buffer']) / self.period
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
