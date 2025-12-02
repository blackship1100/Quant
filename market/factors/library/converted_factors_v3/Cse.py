#!/usr/bin/env python3
"""
Cse因子 - Close Standardized EMA
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CseFactor(BaseFactor):
    """
    Cse因子
    
    原始公式:
    close_standard = (close - rolling_min(n)) / (rolling_max(n) - rolling_min(n))
    Cse = EWM(close_standard, span=n-1)
    
    实现说明:
    先对close做时序标准化, 再做指数平均
    关键特征: EWM的span是n-1
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / period  # span=n-1, alpha=2/(n-1+1)=2/n
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Cse因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'ema': None
            }
        
        state = self._states[symbol]
        close = market_data.close
        
        state['close_queue'].append(close)
        
        if len(state['close_queue']) < self.period:
            return None
        
        # 计算rolling min和max
        close_list = list(state['close_queue'])
        min_val = min(close_list)
        max_val = max(close_list)
        
        # 标准化
        if abs(max_val - min_val) < 1e-10:
            close_standard = 0.0
        else:
            close_standard = (close - min_val) / (max_val - min_val)
        
        # 计算EMA
        if state['ema'] is None:
            state['ema'] = close_standard
        else:
            state['ema'] = self.alpha * close_standard + (1 - self.alpha) * state['ema']
        
        return float(state['ema'])
    
    def reset(self):
        """重置状态"""
        self._states.clear()
