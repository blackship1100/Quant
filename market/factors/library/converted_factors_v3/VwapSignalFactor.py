#!/usr/bin/env python3
"""
VwapSignal因子 - VWAP Signal
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VwapSignalFactor(BaseFactor):
    """
    VwapSignal因子 - VWAP Signal

    公式：
    Typical = (high + low + close) / 3
    MF = volume * Typical
    VOLUME_SUM = sum(volume, n)
    MF_SUM = sum(MF, n)
    VWAP = MF_SUM / VOLUME_SUM
    factor = Typical / VWAP - 1
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low
        volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'volume_window': deque(maxlen=self.period),
                'mf_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]

        # Calculate Typical Price
        tp = (high + low + close) / 3

        # Calculate MF
        mf = volume * tp

        state['volume_window'].append(volume)
        state['mf_window'].append(mf)
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate VWAP
        vol_sum = sum(state['volume_window'])
        mf_sum = sum(state['mf_window'])

        eps = 1e-10
        vwap = mf_sum / (vol_sum + eps)

        if vwap == 0:
            return 0.0

        return tp / vwap - 1
