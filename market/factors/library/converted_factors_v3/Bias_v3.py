#!/usr/bin/env python3
"""
Bias_v3因子 - 对数bias
"""

from typing import Optional, Dict, Any
from collections import deque
import math
from market.factors.base import BaseFactor
from events import KlineEvent


class Bias_v3Factor(BaseFactor):
    """
    Bias_v3因子
    
    原始公式:
    ma = MA(close, n)
    factor = log(close / ma) / 0.03
    
    实现说明:
    使用对数变换的bias，除以0.03进行归一化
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
                'close_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        state['close_buffer'].append(close)
        
        if len(state['close_buffer']) < self.period:
            return None
        
        # 计算MA
        ma = sum(state['close_buffer']) / self.period
        
        if ma == 0 or close == 0:
            return None
        
        # 计算因子 - log bias
        try:
            factor = math.log(close / ma) / 0.03
        except (ValueError, ZeroDivisionError):
            return None
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
