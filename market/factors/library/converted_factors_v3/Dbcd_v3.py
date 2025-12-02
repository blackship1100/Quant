#!/usr/bin/env python3
"""
Dbcd_v3因子 - DBCD使用SMA平滑
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Dbcd_v3Factor(BaseFactor):
    """
    Dbcd_v3因子
    
    原始公式:
    ma = MA(close, n)
    BIAS = (close - ma) / ma * 100
    BIAS_DIF = BIAS - BIAS.shift(3*n)
    Dbcd_v3 = SMA(BIAS_DIF, 3*n+2, 1)
    
    实现说明:
    使用SMA(series, t, m)平滑, 其中m=1表示权重为1/t的加权移动平均
    关键区别: 使用SMA(t, 1)而不是普通MA或EWM
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.m = 3 * period
        self.t = 3 * period + 2
        self.sma_weight = 1.0 / self.t
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Dbcd_v3因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'bias_history': deque(maxlen=self.m),
                'sma_value': None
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
        
        # 计算SMA(BIAS_DIF, t, 1)
        # SMA公式: SMA_t = (SMA_{t-1} * (T - M) + X_t * M) / T
        # 当M=1时: SMA_t = (SMA_{t-1} * (T - 1) + X_t * 1) / T
        if state['sma_value'] is None:
            state['sma_value'] = bias_dif
        else:
            state['sma_value'] = (state['sma_value'] * (self.t - 1) + bias_dif * 1) / self.t
        
        return float(state['sma_value'])
    
    def reset(self):
        """重置状态"""
        self._states.clear()
