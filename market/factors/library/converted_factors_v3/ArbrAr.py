#!/usr/bin/env python3
"""
ArbrAr因子 - ARBR指标的AR部分
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ArbrArFactor(BaseFactor):
    """
    ArbrAr因子
    
    原始公式:
    HO = high - open
    OL = open - low
    factor = SUM(HO, n) / SUM(OL, n) * 100
    
    实现说明:
    ARBR指标的AR部分，人气指标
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
        
        ho = high - open_price
        ol = open_price - low
        
        state['ho_buffer'].append(ho)
        state['ol_buffer'].append(ol)
        
        if len(state['ho_buffer']) < self.period:
            return None
        
        sum_ho = sum(state['ho_buffer'])
        sum_ol = sum(state['ol_buffer'])
        
        if sum_ol == 0:
            return None
        
        factor = sum_ho / sum_ol * 100
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
