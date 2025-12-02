#!/usr/bin/env python3
"""
Typ因子 - 典型价格指标
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class TypFactor(BaseFactor):
    """
    Typ因子 - 典型价格指标

    公式：
    TYP=(CLOSE+HIGH+LOW)/3
    TYPMA1=EMA(TYP,N1)
    TYPMA2=EMA(TYP,N2)  # N2=3*N1
    diff_TYP = TYPMA1 - TYPMA2
    diff_TYP_mean = MA(diff_TYP, N1)
    diff_TYP_std = STD(diff_TYP, N1)
    factor = diff_TYP - diff_TYP_mean / diff_TYP_std
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period2 = period * 3
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'typma1': None,
                'typma2': None,
                'diff_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]

        # Calculate TYP
        typ = (close + high + low) / 3

        # EMA for TYPMA1 and TYPMA2
        alpha1 = 2.0 / (self.period + 1)
        alpha2 = 2.0 / (self.period2 + 1)

        if state['typma1'] is None:
            state['typma1'] = typ
            state['typma2'] = typ
            state['count'] += 1
            return None

        state['typma1'] = alpha1 * typ + (1 - alpha1) * state['typma1']
        state['typma2'] = alpha2 * typ + (1 - alpha2) * state['typma2']

        # Diff
        diff_typ = state['typma1'] - state['typma2']
        state['diff_window'].append(diff_typ)
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Mean and std of diff
        diff_list = list(state['diff_window'])
        diff_mean = sum(diff_list) / len(diff_list)

        # Calculate std
        variance = sum((x - diff_mean) ** 2 for x in diff_list) / len(diff_list)
        diff_std = variance ** 0.5

        if diff_std == 0:
            return 0.0

        return diff_typ - diff_mean / diff_std
