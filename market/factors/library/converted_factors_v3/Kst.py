#!/usr/bin/env python3
"""Kst因子 - Know Sure Thing指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KstFactor(BaseFactor):
    """
    Kst因子 - Know Sure Thing指标

    原理：
    ROC_MA1 = MA(CLOSE - CLOSE[N], N)
    ROC_MA2 = MA(CLOSE - CLOSE[1.5*N], N)
    ROC_MA3 = MA(CLOSE - CLOSE[2*N], N)
    ROC_MA4 = MA(CLOSE - CLOSE[3*N], N)
    KST_IND = ROC_MA1 + ROC_MA2*2 + ROC_MA3*3 + ROC_MA4*4
    KST = MA(KST_IND, N)
    因子值 = KST_IND / KST

    结合不同时间长度的ROC指标
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period2 = int(period * 1.5)
        self.period3 = int(period * 2)
        self.period4 = int(period * 3)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close

        if symbol not in self._states:
            max_period = max(self.period, self.period2, self.period3, self.period4)
            self._states[symbol] = {
                'close_history': deque(maxlen=max_period + 1),
                'roc1_window': deque(maxlen=self.period),
                'roc2_window': deque(maxlen=self.period),
                'roc3_window': deque(maxlen=self.period),
                'roc4_window': deque(maxlen=self.period),
                'kst_ind_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['close_history'].append(close)

        if len(state['close_history']) <= self.period4:
            return None

        # 计算ROC
        roc1 = close - state['close_history'][-self.period - 1] if len(state['close_history']) > self.period else 0
        roc2 = close - state['close_history'][-self.period2 - 1] if len(state['close_history']) > self.period2 else 0
        roc3 = close - state['close_history'][-self.period3 - 1] if len(state['close_history']) > self.period3 else 0
        roc4 = close - state['close_history'][-self.period4 - 1] if len(state['close_history']) > self.period4 else 0

        state['roc1_window'].append(roc1)
        state['roc2_window'].append(roc2)
        state['roc3_window'].append(roc3)
        state['roc4_window'].append(roc4)

        if len(state['roc1_window']) < self.period:
            return None

        # ROC_MA
        roc_ma1 = sum(state['roc1_window']) / len(state['roc1_window'])
        roc_ma2 = sum(state['roc2_window']) / len(state['roc2_window'])
        roc_ma3 = sum(state['roc3_window']) / len(state['roc3_window'])
        roc_ma4 = sum(state['roc4_window']) / len(state['roc4_window'])

        # KST_IND
        kst_ind = roc_ma1 + roc_ma2 * 2 + roc_ma3 * 3 + roc_ma4 * 4

        state['kst_ind_window'].append(kst_ind)

        if len(state['kst_ind_window']) < self.period:
            return None

        # KST = MA(KST_IND, N)
        kst = sum(state['kst_ind_window']) / len(state['kst_ind_window'])

        if abs(kst) < 1e-9:
            return None

        return kst_ind / kst

    def reset(self):
        self._states.clear()
