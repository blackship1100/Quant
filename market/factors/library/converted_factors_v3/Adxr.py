#!/usr/bin/env python3
"""
Adxr因子 - Average Directional Movement Index Rating
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AdxrFactor(BaseFactor):
    """
    Adxr因子
    
    原始公式:
    计算DI+和DI-, 然后:
    adxr_pos = 0.5 * di_pos + 0.5 * di_pos.shift(n)
    adxr_neg = 0.5 * di_neg + 0.5 * di_neg.shift(n)
    Adxr = adxr_pos - adxr_neg
    
    实现说明:
    基于ADX指标, 对DI+和DI-分别做延迟平均, 然后相减
    关键特征: 使用0.5权重平均当前和n期前的值
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Adxr因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'xpdm_queue': deque(maxlen=self.period),
                'xndm_queue': deque(maxlen=self.period),
                'tr_queue': deque(maxlen=self.period),
                'di_pos_history': deque(maxlen=self.period),
                'di_neg_history': deque(maxlen=self.period)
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
        
        state['di_pos_history'].append(di_pos)
        state['di_neg_history'].append(di_neg)
        
        if len(state['di_pos_history']) < self.period:
            return None
        
        # 计算ADXR
        di_pos_delayed = state['di_pos_history'][0]
        di_neg_delayed = state['di_neg_history'][0]
        
        adxr_pos = 0.5 * di_pos + 0.5 * di_pos_delayed
        adxr_neg = 0.5 * di_neg + 0.5 * di_neg_delayed
        
        result = adxr_pos - adxr_neg
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
