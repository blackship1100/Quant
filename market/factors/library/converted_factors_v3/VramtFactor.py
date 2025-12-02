#!/usr/bin/env python3
"""
Vramt因子 - Volume Ratio Amount
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VramtFactor(BaseFactor):
    """
    Vramt因子 - Volume Ratio Amount

    公式：
    AV = if(close > close[1], quote_volume, 0)
    BV = if(close < close[1], quote_volume, 0)
    CV = if(close == close[1], quote_volume, 0)
    AVS = sum(AV, n)
    BVS = sum(BV, n)
    CVS = sum(CV, n)
    VRAMT = (AVS + CVS/2) / (BVS + CVS/2)
    """

    def __init__(self, name: str, period: int = 40, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        quote_volume = market_data.quote_volume

        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': close,
                'av_window': deque(maxlen=self.period),
                'bv_window': deque(maxlen=self.period),
                'cv_window': deque(maxlen=self.period),
                'count': 0
            }
            return None

        state = self._states[symbol]
        prev_close = state['prev_close']

        # Calculate AV, BV, CV
        if close > prev_close:
            av, bv, cv = quote_volume, 0, 0
        elif close < prev_close:
            av, bv, cv = 0, quote_volume, 0
        else:
            av, bv, cv = 0, 0, quote_volume

        state['av_window'].append(av)
        state['bv_window'].append(bv)
        state['cv_window'].append(cv)

        state['prev_close'] = close
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate sums
        avs = sum(state['av_window'])
        bvs = sum(state['bv_window'])
        cvs = sum(state['cv_window'])

        eps = 1e-10
        denominator = bvs + 0.5 * cvs + eps

        return (avs + 0.5 * cvs) / denominator
