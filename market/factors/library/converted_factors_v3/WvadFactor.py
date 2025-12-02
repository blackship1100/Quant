#!/usr/bin/env python3
"""
Wvad因子 - Weighted Volume Accumulation Distribution
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class WvadFactor(BaseFactor):
    """
    Wvad因子 - Weighted Volume Accumulation Distribution

    公式：
    VAD = (close - open) / (high - low) * volume
    WVAD = sum(VAD, n)
    factor = (WVAD - min(WVAD, n)) / (max(WVAD, n) - min(WVAD, n))
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        open_price = market_data.open
        high = market_data.high
        low = market_data.low
        volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'vad_window': deque(maxlen=self.period),
                'wvad_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]

        # Calculate VAD
        hl_diff = high - low
        if hl_diff == 0:
            vad = 0
        else:
            vad = (close - open_price) / hl_diff * volume

        state['vad_window'].append(vad)
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate WVAD
        wvad = sum(state['vad_window'])
        state['wvad_window'].append(wvad)

        if len(state['wvad_window']) < self.period:
            return None

        # Calculate min and max
        wvad_list = list(state['wvad_window'])
        min_wvad = min(wvad_list)
        max_wvad = max(wvad_list)

        # Normalize
        range_wvad = max_wvad - min_wvad
        if range_wvad == 0:
            return 0.5

        return (wvad - min_wvad) / range_wvad
