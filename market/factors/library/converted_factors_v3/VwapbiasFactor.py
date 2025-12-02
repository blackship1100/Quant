#!/usr/bin/env python3
"""
Vwapbias因子 - VWAP Bias
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VwapbiasFactor(BaseFactor):
    """
    Vwapbias因子 - VWAP Bias

    公式：
    vwap = quote_volume / volume
    ma = MA(vwap, n)
    factor = vwap / ma - 1
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        quote_volume = market_data.quote_volume
        volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'vwap_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]

        if volume == 0:
            return None

        # Calculate vwap
        vwap = quote_volume / volume
        state['vwap_window'].append(vwap)
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate MA
        ma = sum(state['vwap_window']) / len(state['vwap_window'])

        eps = 1e-10
        if ma == 0:
            return 0.0

        return vwap / (ma + eps) - 1
