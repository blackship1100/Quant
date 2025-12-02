#!/usr/bin/env python3
"""
Bias_v14因子 - 快慢均线偏离度的成交量加权
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Bias_v14Factor(BaseFactor):
    """
    Bias_v14因子
    
    原始公式:
    ma = MA(close, n)
    ma2 = MA(close, n/2)
    vol_ratio = quote_volume / MA(quote_volume, n)
    mtm = (ma2 / ma - 1) * vol_ratio
    factor = MA(mtm, n)
    
    实现说明:
    快慢均线偏离度的成交量加权移动平均
    """
    
    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period_half = max(1, int(period / 2))
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        quote_volume = market_data.quote_volume
        
        if symbol not in self._states:
            self._states[symbol] = {
                'close_buffer': deque(maxlen=self.period),
                'close_buffer_fast': deque(maxlen=self.period_half),
                'volume_buffer': deque(maxlen=self.period),
                'mtm_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        state['close_buffer'].append(close)
        state['close_buffer_fast'].append(close)
        state['volume_buffer'].append(quote_volume)
        
        if (len(state['close_buffer']) < self.period or 
            len(state['close_buffer_fast']) < self.period_half):
            return None
        
        # 计算MA
        ma = sum(state['close_buffer']) / self.period
        ma2 = sum(state['close_buffer_fast']) / self.period_half
        
        if ma == 0:
            return None
        
        # 计算成交量比率
        vol_ma = sum(state['volume_buffer']) / self.period
        if vol_ma == 0:
            return None
        
        vol_ratio = quote_volume / vol_ma
        
        # 计算mtm
        mtm = (ma2 / ma - 1) * vol_ratio
        state['mtm_buffer'].append(mtm)
        
        if len(state['mtm_buffer']) < self.period:
            return None
        
        # 计算mtm的MA
        factor = sum(state['mtm_buffer']) / self.period
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
