#!/usr/bin/env python3
"""
Amv因子 - 成交量加权价格移动平均
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AmvFactor(BaseFactor):
    """
    Amv因子
    
    原始公式:
    AMOV = volume * (open + close) / 2
    AMV1 = SUM(AMOV, n) / SUM(volume, n)
    factor = (AMV1 - MIN(AMV1, n)) / (MAX(AMV1, n) - MIN(AMV1, n))
    
    实现说明:
    成交量加权的价格移动平均，并进行归一化
    """
    
    def __init__(self, name: str, period: int = 13, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        open_price = market_data.open
        close = market_data.close
        volume = market_data.volume
        
        if symbol not in self._states:
            self._states[symbol] = {
                'amov_buffer': deque(maxlen=self.period),
                'volume_buffer': deque(maxlen=self.period),
                'amv1_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        # 计算AMOV
        amov = volume * (open_price + close) / 2
        
        state['amov_buffer'].append(amov)
        state['volume_buffer'].append(volume)
        
        if len(state['amov_buffer']) < self.period:
            return None
        
        # 计算AMV1
        sum_amov = sum(state['amov_buffer'])
        sum_volume = sum(state['volume_buffer'])
        
        if sum_volume == 0:
            return None
        
        amv1 = sum_amov / sum_volume
        state['amv1_buffer'].append(amv1)
        
        if len(state['amv1_buffer']) < self.period:
            return None
        
        # 归一化
        min_amv1 = min(state['amv1_buffer'])
        max_amv1 = max(state['amv1_buffer'])
        
        if max_amv1 == min_amv1:
            return 0.5
        
        factor = (amv1 - min_amv1) / (max_amv1 - min_amv1)
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
