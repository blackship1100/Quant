#!/usr/bin/env python3
"""
Volume因子 - 成交额总和
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VolumeFactor(BaseFactor):
    """
    Volume因子 - 成交额总和

    公式：
    factor = sum(quote_volume, n)
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        quote_volume = market_data.quote_volume

        if symbol not in self._states:
            self._states[symbol] = {
                'quote_volume_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]
        state['quote_volume_window'].append(quote_volume)
        state['count'] += 1

        return float(sum(state['quote_volume_window']))
