#!/usr/bin/env python3
"""
Ar因子 - 人气指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ArFactor(BaseFactor):
    """
    Ar因子
    
    原始公式:
    v1 = SUM(high - open, n)
    v2 = SUM(open - low, n)
    factor = 100 * v1 / v2
    
    实现说明:
    衡量开盘价在最高价、最低价之间的位置
    """
    
    def __init__(self, name: str, period: int = 26, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low
        open_price = market_data.open
        
        if symbol not in self._states:
            self._states[symbol] = {
                'ho_buffer': deque(maxlen=self.period),
                'ol_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        # 计算high-open和open-low
        ho = high - open_price
        ol = open_price - low
        
        state['ho_buffer'].append(ho)
        state['ol_buffer'].append(ol)
        
        if len(state['ho_buffer']) < self.period:
            return None
        
        # 计算v1和v2
        v1 = sum(state['ho_buffer'])
        v2 = sum(state['ol_buffer'])
        
        if v2 == 0:
            return None
        
        factor = 100 * v1 / v2
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
