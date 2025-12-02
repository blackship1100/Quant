#!/usr/bin/env python3
"""
Wad因子 - Williams Accumulation Distribution
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class WadFactor(BaseFactor):
    """
    Wad因子 - Williams Accumulation Distribution

    公式：
    TRH = max(high, close[1])
    TRL = min(low, close[1])
    AD = if(close > close[1], close - TRL, close - TRH)
    AD = if(close == close[1], 0, AD)
    WAD = cumsum(AD)
    WADMA = MA(WAD, n)
    factor = WAD / WADMA
    """

    def __init__(self, name: str, period: int = 20, **params):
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
                'wad': 0.0,
                'wad_window': deque(maxlen=self.period),
                'count': 0
            }
            return None

        state = self._states[symbol]
        prev_close = state['prev_close']

        # Calculate TRH and TRL
        trh = max(high, prev_close)
        trl = min(low, prev_close)

        # Calculate AD
        if close > prev_close:
            ad = close - trl
        elif close < prev_close:
            ad = close - trh
        else:
            ad = 0

        # Update WAD (cumulative)
        state['wad'] += ad
        wad = state['wad']

        state['wad_window'].append(wad)
        state['prev_close'] = close
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate WADMA
        wadma = sum(state['wad_window']) / len(state['wad_window'])

        eps = 1e-10
        return wad / (wadma + eps)
