#!/usr/bin/env python3
"""
Adxrneg因子 - ADXR负向指标（仅DI-）
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AdxrnegFactor(BaseFactor):
    """
    Adxrneg因子
    
    原始公式:
    只计算DI-, 然后:
    signal = 0.5 * di_neg + 0.5 * di_neg.shift(n)
    factor = scale_01(signal, n)
    
    实现说明:
    只关注负向指标DI-, 并进行标准化
    关键特征: 仅使用XNDM, 最后做scale_01标准化
    """
    
    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}
    
    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Adxrneg因子"""
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'xndm_queue': deque(maxlen=self.period),
                'tr_queue': deque(maxlen=self.period),
                'di_neg_history': deque(maxlen=self.period),
                'signal_history': deque(maxlen=self.period)
            }
        
        state = self._states[symbol]
        
        if state['prev_high'] is None:
            state['prev_high'] = market_data.high
            state['prev_low'] = market_data.low
            return None
        
        # 计算MAX_HIGH和MAX_LOW
        max_high = max(0, market_data.high - state['prev_high'])
        max_low = max(0, state['prev_low'] - market_data.low)
        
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
        
        state['xndm_queue'].append(xndm)
        state['tr_queue'].append(tr)
        state['prev_high'] = market_data.high
        state['prev_low'] = market_data.low
        
        if len(state['xndm_queue']) < self.period:
            return None
        
        # 计算NDM, TR_SUM
        ndm = sum(state['xndm_queue'])
        tr_sum = sum(state['tr_queue'])
        
        if tr_sum < 1e-10:
            return None
        
        # 计算DI-
        di_neg = ndm / tr_sum
        state['di_neg_history'].append(di_neg)
        
        if len(state['di_neg_history']) < self.period:
            return None
        
        # 计算signal
        di_neg_delayed = state['di_neg_history'][0]
        signal = 0.5 * di_neg + 0.5 * di_neg_delayed
        state['signal_history'].append(signal)
        
        # scale_01标准化
        if len(state['signal_history']) < 2:
            return 0.0
        
        history = list(state['signal_history'])
        min_s = min(history)
        max_s = max(history)
        
        if abs(max_s - min_s) < 1e-10:
            return 0.0
        
        result = (signal - min_s) / (max_s - min_s + 1e-9)
        return float(result)
    
    def reset(self):
        """重置状态"""
        self._states.clear()
