#!/usr/bin/env python3
"""
ArbrBr因子 - ARBR指标的BR部分
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ArbrBrFactor(BaseFactor):
    """
    ArbrBr因子
    
    原始公式:
    HC = high - close.shift(1)
    CL = close.shift(1) - low
    factor = SUM(HC, n) / SUM(CL, n) * 100
    
    实现说明:
    ARBR指标的BR部分，意愿指标
    """
    
    def __init__(self, name: str, period: int = 26, **params):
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
                'prev_close': None,
                'hc_buffer': deque(maxlen=self.period),
                'cl_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        if state['prev_close'] is None:
            state['prev_close'] = close
            return None
        
        hc = high - state['prev_close']
        cl = state['prev_close'] - low
        
        state['hc_buffer'].append(hc)
        state['cl_buffer'].append(cl)
        
        state['prev_close'] = close
        
        if len(state['hc_buffer']) < self.period:
            return None
        
        sum_hc = sum(state['hc_buffer'])
        sum_cl = sum(state['cl_buffer'])
        
        if sum_cl == 0:
            return None
        
        factor = sum_hc / sum_cl * 100
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
