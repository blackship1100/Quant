#!/usr/bin/env python3
"""
VidyaV5因子 - Variable Index Dynamic Average V5
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VidyaV5Factor(BaseFactor):
    """
    VidyaV5因子 - VIDYA指标V5版本

    公式：
    _ts = (high + low + close) / 3
    VI = abs(_ts - _ts[n]) / sum(abs(_ts - _ts[1]), n)
    VIDYA = VI * _ts + (1 - VI) * _ts[1]
    factor = close / VIDYA
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'ts_window': deque(maxlen=self.period + 1),
                'ts_diff_window': deque(maxlen=self.period),
                'prev_vidya': None,
                'count': 0
            }

        state = self._states[symbol]

        # Calculate ts
        ts = (high + low + close) / 3.0
        state['ts_window'].append(ts)
        state['count'] += 1

        if state['count'] < 2:
            return None

        # Calculate ts diff
        ts_list = list(state['ts_window'])
        ts_diff = abs(ts - ts_list[-2])
        state['ts_diff_window'].append(ts_diff)

        if state['count'] < self.period + 1:
            return None

        # Calculate VI
        ts_change_n = abs(ts_list[-1] - ts_list[0])
        ts_diff_sum = sum(state['ts_diff_window'])

        if ts_diff_sum == 0:
            vi = 0
        else:
            vi = ts_change_n / ts_diff_sum

        # Calculate VIDYA
        if state['prev_vidya'] is None:
            vidya = ts
        else:
            vidya = vi * ts + (1 - vi) * state['prev_vidya']

        state['prev_vidya'] = vidya

        if vidya == 0:
            return 1.0

        return close / vidya
