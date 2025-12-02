#!/usr/bin/env python3
"""
Dbcd因子 - Difference Between Close and Drift
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DbcdFactor(BaseFactor):
    """
    Dbcd因子
    
    原始公式:
    ma = MA(close, n)
    BIAS = (close - ma) / ma * 100
    BIAS_DIF = BIAS - BIAS.shift(3*n)
    Dbcd = MA(BIAS_DIF, 3*n+2)
    
    实现说明:
    使用简单移动平均计算BIAS_DIF的平滑
    关键特征: shift周期为3*n, MA周期为3*n+2
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.m = 3 * period
        self.t = 3 * period + 2
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Dbcd因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'bias_history': deque(maxlen=self.m),
                'bias_dif_queue': deque(maxlen=self.t)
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
        
        # 计算BIAS
        bias = (close - ma) / ma * 100
        state['bias_history'].append(bias)
        
        if len(state['bias_history']) < self.m:
            return None
        
        # 计算BIAS_DIF
        bias_delayed = state['bias_history'][0]
        bias_dif = bias - bias_delayed
        state['bias_dif_queue'].append(bias_dif)
        
        if len(state['bias_dif_queue']) < self.t:
            return None
        
        # 计算MA(BIAS_DIF, t)
        result = sum(state['bias_dif_queue']) / len(state['bias_dif_queue'])
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
