#!/usr/bin/env python3
"""
VixBw因子 - VIX Bollinger Width
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VixBwFactor(BaseFactor):
    """
    VixBw因子 - VIX Bollinger Width

    公式：
    vix = close / close[n] - 1  # MTM
    vix_median = MA(vix, n)
    vix_std = STD(vix, n)
    vix_score = abs(vix - vix_median) / vix_std
    max_score = MA(vix_score, n).shift(1)
    min_score = min(vix_score, n).shift(1)
    vix_upper = vix_median + max_score * vix_std
    vix_lower = vix_median - max_score * vix_std
    factor = (vix_upper - vix_lower) * sign(vix_median.diff(n))
    当sign(vix_median.diff(n))与sign(vix_median.diff(1))或shift(1)不一致时，factor=0
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period + 1),
                'vix_window': deque(maxlen=self.period),
                'vix_score_window': deque(maxlen=self.period),
                'vix_median_window': deque(maxlen=self.period + 1),
                'prev_max_score': None,
                'prev_min_score': None,
                'prev_diff1': None,
                'prev_diff1_shifted': None,
                'count': 0
            }

        state = self._states[symbol]
        state['close_window'].append(close)
        state['count'] += 1

        if state['count'] < self.period + 1:
            return None

        # Calculate VIX (MTM)
        close_list = list(state['close_window'])
        vix = close_list[-1] / close_list[0] - 1
        state['vix_window'].append(vix)

        if len(state['vix_window']) < self.period:
            return None

        # Calculate vix_median and vix_std
        vix_list = list(state['vix_window'])
        vix_median = sum(vix_list) / len(vix_list)
        variance = sum((x - vix_median) ** 2 for x in vix_list) / len(vix_list)
        vix_std = variance ** 0.5

        state['vix_median_window'].append(vix_median)

        if vix_std == 0:
            vix_score = 0
        else:
            vix_score = abs(vix - vix_median) / vix_std

        state['vix_score_window'].append(vix_score)

        if len(state['vix_score_window']) < self.period:
            return None

        # Calculate max and min of vix_score shifted by 1
        max_score = state['prev_max_score'] if state['prev_max_score'] is not None else sum(state['vix_score_window']) / len(state['vix_score_window'])
        min_score = state['prev_min_score'] if state['prev_min_score'] is not None else min(state['vix_score_window'])

        state['prev_max_score'] = sum(state['vix_score_window']) / len(state['vix_score_window'])
        state['prev_min_score'] = min(state['vix_score_window'])

        # Calculate vix_upper and vix_lower
        vix_upper = vix_median + max_score * vix_std
        vix_lower = vix_median - max_score * vix_std

        # Calculate sign of vix_median.diff(n)
        if len(state['vix_median_window']) < self.period + 1:
            return None

        vix_median_list = list(state['vix_median_window'])
        diff_n = vix_median_list[-1] - vix_median_list[0]
        sign_diff_n = 1 if diff_n > 0 else (-1 if diff_n < 0 else 0)

        # Calculate diff(1) and diff(1).shift(1)
        diff_1 = vix_median_list[-1] - vix_median_list[-2]
        sign_diff_1 = 1 if diff_1 > 0 else (-1 if diff_1 < 0 else 0)

        # Check conditions
        if state['prev_diff1'] is not None:
            sign_prev_diff_1 = 1 if state['prev_diff1'] > 0 else (-1 if state['prev_diff1'] < 0 else 0)
            if sign_diff_n != sign_diff_1 or sign_diff_n != sign_prev_diff_1:
                state['prev_diff1'] = diff_1
                return 0.0

        state['prev_diff1'] = diff_1

        return (vix_upper - vix_lower) * sign_diff_n
