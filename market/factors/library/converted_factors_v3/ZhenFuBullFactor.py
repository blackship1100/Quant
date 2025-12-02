#!/usr/bin/env python3
"""
ZhenFuBull因子 - 牛市振幅
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ZhenFuBullFactor(BaseFactor):
    """
    ZhenFuBull因子 - 牛市振幅

    公式：
    high = max(close, open)
    low = min(close, open)
    high_max = max(high, n).shift(1)
    low_min = min(low, n).shift(1)
    factor = (close - high_max) / close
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
                'prev_high_max': None,
                'prev_low_min': None,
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

        # Use shifted values
        if state['prev_high_max'] is None or state['prev_low_min'] is None:
            state['prev_high_max'] = high_max
            state['prev_low_min'] = low_min
            return None

        eps = 1e-10
        result = (close - state['prev_high_max']) / (close + eps)

        state['prev_high_max'] = high_max
        state['prev_low_min'] = low_min

        return result
