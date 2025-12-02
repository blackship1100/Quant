#!/usr/bin/env python3
"""
Adxrpos因子 - ADXR正向指标（仅DI+）
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AdxrposFactor(BaseFactor):
    """
    Adxrpos因子
    
    原始公式:
    只计算DI+, 然后:
    Adxrpos = 0.5 * di_pos + 0.5 * di_pos.shift(n)
    
    实现说明:
    只关注正向指标DI+
    关键特征: 仅使用XPDM, 不做scale_01标准化
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Adxrpos因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'xpdm_queue': deque(maxlen=self.period),
                'tr_queue': deque(maxlen=self.period),
                'di_pos_history': deque(maxlen=self.period)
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
        
        # 计算TR
        tr = max(
            abs(market_data.high - market_data.low),
            abs(market_data.high - market_data.close),
            abs(market_data.low - market_data.close)
        )
        
        state['xpdm_queue'].append(xpdm)
        state['tr_queue'].append(tr)
        state['prev_high'] = market_data.high
        state['prev_low'] = market_data.low
        
        if len(state['xpdm_queue']) < self.period:
            return None
        
        # 计算PDM, TR_SUM
        pdm = sum(state['xpdm_queue'])
        tr_sum = sum(state['tr_queue'])
        
        if tr_sum < 1e-10:
            return None
        
        # 计算DI+
        di_pos = pdm / tr_sum
        state['di_pos_history'].append(di_pos)
        
        if len(state['di_pos_history']) < self.period:
            return None
        
        # 计算Adxrpos
        di_pos_delayed = state['di_pos_history'][0]
        result = 0.5 * di_pos + 0.5 * di_pos_delayed
        
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
