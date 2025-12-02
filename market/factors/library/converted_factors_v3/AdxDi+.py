#!/usr/bin/env python3
"""
AdxDi+因子 - ADX的DI+指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AdxDiPlusFactor(BaseFactor):
    """
    AdxDi+因子
    
    原始公式:
    max_high = max(high - high.shift(1), 0)
    max_low = max(low.shift(1) - low, 0)
    XPDM = max_high if max_high > max_low else 0
    PDM = SUM(XPDM, n)
    TR = max(abs(high - low), abs(high - close.shift(1)), abs(low - close.shift(1)))
    TR_sum = SUM(TR, n)
    DI+ = PDM / TR
    
    实现说明:
    计算ADX的正向方向指标DI+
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
                'pdm_buffer': deque(maxlen=self.period),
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
        
        # 计算XPDM
        xpdm = max_high if max_high > max_low else 0
        
        # 计算TR
        c1 = abs(high - low)
        c2 = abs(high - state['prev_close'])
        c3 = abs(low - state['prev_close'])
        tr = max(c1, c2, c3)
        
        # 添加到buffer
        state['pdm_buffer'].append(xpdm)
        state['tr_buffer'].append(tr)
        
        # 更新状态
        state['prev_high'] = high
        state['prev_low'] = low
        state['prev_close'] = close
        
        if len(state['pdm_buffer']) < self.period:
            return None
        
        # 计算PDM和TR_sum
        pdm = sum(state['pdm_buffer'])
        tr_sum = sum(state['tr_buffer'])
        
        if tr_sum == 0:
            return None
        
        # 计算DI+，注意原始代码用的是TR不是TR_sum
        # 但这里我们用TR (当前TR值)
        if tr == 0:
            return None
        
        factor = pdm / tr
        
        return factor
    
    def reset(self):
        """重置状态"""
        self._states.clear()
