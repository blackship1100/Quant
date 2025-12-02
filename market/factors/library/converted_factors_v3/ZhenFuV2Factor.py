#!/usr/bin/env python3
"""
ZhenFuV2因子 - 振幅V2版本
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ZhenFuV2Factor(BaseFactor):
    """
    ZhenFuV2因子 - 振幅V2版本

    公式：
    high = max(close, open)
    low = min(close, open)
    high_max = max(high, n)
    low_min = min(low, n)
    factor = high_max / low_min - 1
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        open_price = market_data.open

        if symbol not in self._states:
            self._states[symbol] = {
                'high_window': deque(maxlen=self.period),
                'low_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]

        # Calculate high and low
        high_val = max(close, open_price)
        low_val = min(close, open_price)

        state['high_window'].append(high_val)
        state['low_window'].append(low_val)
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate max high and min low
        high_max = max(state['high_window'])
        low_min = min(state['low_window'])

        eps = 1e-10
        return high_max / (low_min + eps) - 1
