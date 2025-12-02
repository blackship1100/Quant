#!/usr/bin/env python3
"""
ViPlus因子 - Vortex Indicator Plus
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ViPlusFactor(BaseFactor):
    """
    ViPlus因子 - Vortex Indicator Plus (Vi+)

    公式：
    TR = max(abs(high - low), abs(low - close[1]), abs(high - close[1]))
    VMPOS = abs(high - low[1])
    SUMPOS = sum(VMPOS, n)
    TRSUM = sum(TR, n)
    Vi+ = SUMPOS / TRSUM
    """

    def __init__(self, name: str, period: int = 40, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': close,
                'prev_low': low,
                'tr_window': deque(maxlen=self.period),
                'vmpos_window': deque(maxlen=self.period),
                'count': 0
            }
            return None

        state = self._states[symbol]

        # Calculate TR
        c1 = abs(high - low)
        c2 = abs(low - state['prev_close'])
        c3 = abs(high - state['prev_close'])
        tr = max(c1, c2, c3)

        # Calculate VMPOS
        vmpos = abs(high - state['prev_low'])

        state['tr_window'].append(tr)
        state['vmpos_window'].append(vmpos)

        state['prev_close'] = close
        state['prev_low'] = low
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate sums
        sumpos = sum(state['vmpos_window'])
        trsum = sum(state['tr_window'])

        if trsum == 0:
            return 0.0

        return sumpos / trsum
