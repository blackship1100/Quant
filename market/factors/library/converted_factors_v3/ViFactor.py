#!/usr/bin/env python3
"""
Vi因子 - Vortex Indicator
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ViFactor(BaseFactor):
    """
    Vi因子 - Vortex Indicator

    公式：
    TR = max(abs(high - low), abs(low - close[1]), abs(high - close[1]))
    VMPOS = abs(high - low[1])
    VMNEG = abs(low - high[1])
    SUMPOS = sum(VMPOS, n)
    SUMNEG = sum(VMNEG, n)
    TRSUM = sum(TR, n)
    Vi+ = SUMPOS / TRSUM
    Vi- = SUMNEG / TRSUM
    factor = Vi+ - Vi-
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
                'prev_high': high,
                'tr_window': deque(maxlen=self.period),
                'vmpos_window': deque(maxlen=self.period),
                'vmneg_window': deque(maxlen=self.period),
                'count': 0
            }
            return None

        state = self._states[symbol]

        # Calculate TR
        c1 = abs(high - low)
        c2 = abs(low - state['prev_close'])
        c3 = abs(high - state['prev_close'])
        tr = max(c1, c2, c3)

        # Calculate VMPOS and VMNEG
        vmpos = abs(high - state['prev_low'])
        vmneg = abs(low - state['prev_high'])

        state['tr_window'].append(tr)
        state['vmpos_window'].append(vmpos)
        state['vmneg_window'].append(vmneg)

        state['prev_close'] = close
        state['prev_low'] = low
        state['prev_high'] = high
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate sums
        sumpos = sum(state['vmpos_window'])
        sumneg = sum(state['vmneg_window'])
        trsum = sum(state['tr_window'])

        if trsum == 0:
            return 0.0

        vi_plus = sumpos / trsum
        vi_minus = sumneg / trsum

        return vi_plus - vi_minus
