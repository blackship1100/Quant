#!/usr/bin/env python3
"""
Bias_v2因子 - 线性回归平滑的bias
"""

from typing import Optional, Dict, Any
from collections import deque
import numpy as np
from market.factors.base import BaseFactor
from events import KlineEvent


class Bias_v2Factor(BaseFactor):
    """
    Bias_v2因子
    
    原始公式:
    new_close = LINEARREG(close, n)
    new_close = EMA(new_close, n)
    ma = MA(new_close, n)
    close_adj = (high + low) / 2 * volume
    factor = close_adj / ma - 1
    
    实现说明:
    使用线性回归和EMA平滑后计算bias
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close
        volume = market_data.volume
        
        if symbol not in self._states:
            self._states[symbol] = {
                'close_buffer': deque(maxlen=self.period),
                'new_close_ema': None,
                'new_close_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        state['close_buffer'].append(close)
        
        if len(state['close_buffer']) < self.period:
            return None
        
        # 线性回归
        x = np.arange(len(state['close_buffer']))
        y = np.array(state['close_buffer'])
        
        # 简单线性回归: y = a + b*x
        n = len(x)
        if n < 2:
            return None
        
        x_mean = np.mean(x)
        y_mean = np.mean(y)
        
        numerator = np.sum((x - x_mean) * (y - y_mean))
        denominator = np.sum((x - x_mean) ** 2)
        
        if denominator == 0:
            new_close = close
        else:
            b = numerator / denominator
            a = y_mean - b * x_mean
            new_close = a + b * x[-1]
        
        # EMA平滑
        if state['new_close_ema'] is None:
            state['new_close_ema'] = new_close
        else:
            state['new_close_ema'] = self.alpha * new_close + (1 - self.alpha) * state['new_close_ema']
        
        state['new_close_buffer'].append(state['new_close_ema'])
        
        if len(state['new_close_buffer']) < self.period:
            return None
        
        # 计算MA
        ma = sum(state['new_close_buffer']) / self.period
        
        if ma == 0:
            return None
        
        # 计算调整后的close
        close_adj = (high + low) / 2 * volume
        
        # 计算因子
        factor = close_adj / ma - 1
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
