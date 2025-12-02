#!/usr/bin/env python3
"""
AdxDi-因子 - ADX的DI-指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AdxDiMinusFactor(BaseFactor):
    """
    AdxDi-因子
    
    原始公式:
    max_high = max(high - high.shift(1), 0)
    max_low = max(low.shift(1) - low, 0)
    XNDM = max_low if max_low > max_high else 0
    NDM = SUM(XNDM, n)
    TR = max(abs(high - low), abs(high - close.shift(1)), abs(low - close.shift(1)))
    DI- = NDM / TR
    
    实现说明:
    计算ADX的负向方向指标DI-
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close
        
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'prev_close': None,
                'ndm_buffer': deque(maxlen=self.period),
                'tr_buffer': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        if state['prev_high'] is None:
            state['prev_high'] = high
            state['prev_low'] = low
            state['prev_close'] = close
            return None
        
        # 计算max_high和max_low
        max_high = max(high - state['prev_high'], 0)
        max_low = max(state['prev_low'] - low, 0)
        
        # 计算XNDM
        xndm = max_low if max_low > max_high else 0
        
        # 计算TR
        c1 = abs(high - low)
        c2 = abs(high - state['prev_close'])
        c3 = abs(low - state['prev_close'])
        tr = max(c1, c2, c3)
        
        # 添加到buffer
        state['ndm_buffer'].append(xndm)
        state['tr_buffer'].append(tr)
        
        # 更新状态
        state['prev_high'] = high
        state['prev_low'] = low
        state['prev_close'] = close
        
        if len(state['ndm_buffer']) < self.period:
            return None
        
        # 计算NDM
        ndm = sum(state['ndm_buffer'])
        
        if tr == 0:
            return None
        
        factor = ndm / tr
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
