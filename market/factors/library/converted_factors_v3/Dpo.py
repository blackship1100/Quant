#!/usr/bin/env python3
"""
Dpo因子 - Detrended Price Oscillator
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DpoFactor(BaseFactor):
    """
    Dpo因子
    
    原始公式:
    median = MA(close, n)
    Dpo = (close - median.shift(n/2+1)) / (median + eps)
    
    实现说明:
    使用延迟的MA来去除长期趋势
    关键特征: shift周期为n/2+1
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.shift = int(period / 2) + 1
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Dpo因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'median_history': deque(maxlen=self.shift)
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        state['close_queue'].append(close)
        
        if len(state['close_queue']) < self.period:
            return None
        
        # 计算median (MA)
        median = sum(state['close_queue']) / len(state['close_queue'])
        state['median_history'].append(median)
        
        if len(state['median_history']) < self.shift:
            return None
        
        # 获取延迟的median
        median_delayed = state['median_history'][0]
        
        # 避免除零
        if abs(median_delayed) < self.eps:
            return 0.0
        
        result = (close - median_delayed) / (median_delayed + self.eps)
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
