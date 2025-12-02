#!/usr/bin/env python3
"""
Bias36ma因子 - 3/6周期bias差值的移动平均
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Bias36maFactor(BaseFactor):
    """
    Bias36ma因子
    
    原始公式:
    bias36 = MA(close, 3) - MA(close, 6)
    factor = MA(bias36, n)
    
    实现说明:
    计算短期bias差值的移动平均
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
                'close_buffer_3': deque(maxlen=3),
                'close_buffer_6': deque(maxlen=6),
                'bias36_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        state['close_buffer_3'].append(close)
        state['close_buffer_6'].append(close)
        
        if len(state['close_buffer_3']) < 3 or len(state['close_buffer_6']) < 6:
            return None
        
        # 计算MA(3)和MA(6)
        ma3 = sum(state['close_buffer_3']) / 3
        ma6 = sum(state['close_buffer_6']) / 6
        
        # 计算bias36
        bias36 = ma3 - ma6
        state['bias36_buffer'].append(bias36)
        
        if len(state['bias36_buffer']) < self.period:
            return None
        
        # 计算bias36_ma
        factor = sum(state['bias36_buffer']) / self.period
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
