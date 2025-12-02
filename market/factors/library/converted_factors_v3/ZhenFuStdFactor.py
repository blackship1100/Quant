#!/usr/bin/env python3
"""
ZhenFuStd因子 - 振幅标准差
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ZhenFuStdFactor(BaseFactor):
    """
    ZhenFuStd因子 - 振幅标准差

    公式：
    振幅 = (high - low) / open - 1
    factor = std(振幅, n)
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low
        open_price = market_data.open

        if symbol not in self._states:
            self._states[symbol] = {
                'zf_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]

        # Calculate 振幅
        if open_price == 0:
            zf = 0
        else:
            zf = (high - low) / open_price - 1

        state['zf_window'].append(zf)
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate std
        zf_list = list(state['zf_window'])
        mean = sum(zf_list) / len(zf_list)
        variance = sum((x - mean) ** 2 for x in zf_list) / len(zf_list)
        std = variance ** 0.5

        return std
