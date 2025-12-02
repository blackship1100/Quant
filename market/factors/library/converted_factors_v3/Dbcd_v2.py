#!/usr/bin/env python3
"""
Dbcd_v2因子 - DBCD使用EWM平滑
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Dbcd_v2Factor(BaseFactor):
    """
    Dbcd_v2因子
    
    原始公式:
    ma = MA(close, n)
    bias = 100 * (close - ma) / ma
    bias_dif = bias - bias.shift(3*n+1)
    Dbcd_v2 = EWM(bias_dif, alpha=1/(3*n+2))
    
    实现说明:
    使用EWM而不是简单MA, shift周期为3*n+1
    关键区别: EWM平滑, shift周期3*n+1而不是3*n
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.m = 3 * period + 1
        self.alpha = 1.0 / (3 * period + 2)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Dbcd_v2因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'bias_history': deque(maxlen=self.m),
                'dbcd': None
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        state['close_queue'].append(close)
        
        if len(state['close_queue']) < self.period:
            return None
        
        # 计算MA
        ma = sum(state['close_queue']) / len(state['close_queue'])
        
        # 避免除零
        if abs(ma) < 1e-10:
            return None
        
        # 计算bias
        bias = 100 * (close - ma) / ma
        state['bias_history'].append(bias)
        
        if len(state['bias_history']) < self.m:
            return None
        
        # 计算bias_dif
        bias_delayed = state['bias_history'][0]
        bias_dif = bias - bias_delayed
        
        # 计算EWM
        if state['dbcd'] is None:
            state['dbcd'] = bias_dif
        else:
            state['dbcd'] = self.alpha * bias_dif + (1 - self.alpha) * state['dbcd']
        
        return float(state['dbcd'])
    
    def reset(self):
        """重置状态"""
        self._states.clear()
