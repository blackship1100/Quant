#!/usr/bin/env python3
"""
Adxr_v2因子 - ADXR的变体版本
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Adxr_v2Factor(BaseFactor):
    """
    Adxr_v2因子
    
    原始公式:
    计算DI+和DI-, 然后:
    adxr = di_pos - di_neg
    Adxr_v2 = 0.5 * adxr + 0.5 * adxr.shift(n)
    
    实现说明:
    先计算DI差值, 再对差值做延迟平均
    关键区别: 与Adxr不同, 这里是先做差再平均
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Adxr_v2因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'xpdm_queue': deque(maxlen=self.period),
                'xndm_queue': deque(maxlen=self.period),
                'tr_queue': deque(maxlen=self.period),
                'adxr_history': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        if state['prev_high'] is None:
            state['prev_high'] = market_data.high
            state['prev_low'] = market_data.low
            return None
        
        # 计算MAX_HIGH和MAX_LOW
        max_high = max(0, market_data.high - state['prev_high'])
        max_low = max(0, state['prev_low'] - market_data.low)
        
        # 计算XPDM
        if max_high > max_low:
            xpdm = max(0, market_data.high - state['prev_high'])
        else:
            xpdm = 0.0
        
        # 计算XNDM
        if max_low > max_high:
            xndm = max(0, state['prev_low'] - market_data.low)
        else:
            xndm = 0.0
        
        # 计算TR
        tr = max(
            abs(market_data.high - market_data.low),
            abs(market_data.high - market_data.close),
            abs(market_data.low - market_data.close)
        )
        
        state['xpdm_queue'].append(xpdm)
        state['xndm_queue'].append(xndm)
        state['tr_queue'].append(tr)
        state['prev_high'] = market_data.high
        state['prev_low'] = market_data.low
        
        if len(state['xpdm_queue']) < self.period:
            return None
        
        # 计算PDM, NDM, TR_SUM
        pdm = sum(state['xpdm_queue'])
        ndm = sum(state['xndm_queue'])
        tr_sum = sum(state['tr_queue'])
        
        if tr_sum < 1e-10:
            return None
        
        # 计算DI+和DI-
        di_pos = pdm / tr_sum
        di_neg = ndm / tr_sum
        
        # 计算adxr
        adxr = di_pos - di_neg
        state['adxr_history'].append(adxr)
        
        if len(state['adxr_history']) < self.period:
            return None
        
        # 计算Adxr_v2: 当前和延迟的平均
        adxr_delayed = state['adxr_history'][0]
        result = 0.5 * adxr + 0.5 * adxr_delayed
        
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
