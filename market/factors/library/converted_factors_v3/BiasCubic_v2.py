#!/usr/bin/env python3
"""
BiasCubic_v2因子 - 三个bias相乘的成交量加权
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BiasCubic_v2Factor(BaseFactor):
    """
    BiasCubic_v2因子
    
    原始公式:
    ma_1 = MA(close, n/2)
    ma_2 = MA(close, n)
    ma_3 = MA(close, 2*n)
    bias_1 = close / ma_1 - 1
    bias_2 = close / ma_2 - 1
    bias_3 = close / ma_3 - 1
    vol_ratio = quote_volume / MA(quote_volume, n)
    mtm = bias_1 * bias_2 * bias_3 * vol_ratio
    factor = MA(mtm, n)
    
    实现说明:
    三个不同周期的bias相乘，并用成交量比率加权
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period_half = max(1, int(period / 2))
        self.period_double = period * 2
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        quote_volume = market_data.quote_volume
        
        if symbol not in self._states:
            self._states[symbol] = {
                'close_buffer_1': deque(maxlen=self.period_half),
                'close_buffer_2': deque(maxlen=self.period),
                'close_buffer_3': deque(maxlen=self.period_double),
                'volume_buffer': deque(maxlen=self.period),
                'mtm_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        state['close_buffer_1'].append(close)
        state['close_buffer_2'].append(close)
        state['close_buffer_3'].append(close)
        state['volume_buffer'].append(quote_volume)
        
        if (len(state['close_buffer_1']) < self.period_half or 
            len(state['close_buffer_2']) < self.period or 
            len(state['close_buffer_3']) < self.period_double):
            return None
        
        # 计算三个MA
        ma_1 = sum(state['close_buffer_1']) / self.period_half
        ma_2 = sum(state['close_buffer_2']) / self.period
        ma_3 = sum(state['close_buffer_3']) / self.period_double
        
        if ma_1 == 0 or ma_2 == 0 or ma_3 == 0:
            return None
        
        # 计算三个bias
        bias_1 = close / ma_1 - 1
        bias_2 = close / ma_2 - 1
        bias_3 = close / ma_3 - 1
        
        # 计算成交量比率
        vol_ma = sum(state['volume_buffer']) / self.period
        if vol_ma == 0:
            return None
        
        vol_ratio = quote_volume / vol_ma
        
        # 计算mtm
        mtm = bias_1 * bias_2 * bias_3 * vol_ratio
        state['mtm_buffer'].append(mtm)
        
        if len(state['mtm_buffer']) < self.period:
            return None
        
        # 计算最终因子
        factor = sum(state['mtm_buffer']) / self.period
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
