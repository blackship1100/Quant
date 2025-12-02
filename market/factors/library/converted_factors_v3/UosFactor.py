#!/usr/bin/env python3
"""
Uos因子 - Ultimate Oscillator
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class UosFactor(BaseFactor):
    """
    Uos因子 - Ultimate Oscillator

    公式：
    M=n, N=2*n, O=4*n
    TH = max(high, ref_close)
    TL = min(low, ref_close)
    TR = TH - TL
    XR = close - TL
    XRM = sum(XR, M) / sum(TR, M)
    XRN = sum(XR, N) / sum(TR, N)
    XRO = sum(XR, O) / sum(TR, O)
    UOS = 100 * (XRM*N*O + XRN*M*O + XRO*M*N) / (M*N + M*O + N*O)
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.m = period
        self.n = 2 * period
        self.o = 4 * period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': close,
                'xr_m': deque(maxlen=self.m),
                'tr_m': deque(maxlen=self.m),
                'xr_n': deque(maxlen=self.n),
                'tr_n': deque(maxlen=self.n),
                'xr_o': deque(maxlen=self.o),
                'tr_o': deque(maxlen=self.o),
                'count': 0
            }
            return None

        state = self._states[symbol]
        prev_close = state['prev_close']

        # Calculate TH, TL, TR, XR
        th = max(high, prev_close)
        tl = min(low, prev_close)
        tr = th - tl
        xr = close - tl

        # Update windows
        state['xr_m'].append(xr)
        state['tr_m'].append(tr)
        state['xr_n'].append(xr)
        state['tr_n'].append(tr)
        state['xr_o'].append(xr)
        state['tr_o'].append(tr)

        state['prev_close'] = close
        state['count'] += 1

        if state['count'] < self.o:
            return None

        # Calculate sums
        xr_sum_m = sum(state['xr_m'])
        tr_sum_m = sum(state['tr_m'])
        xr_sum_n = sum(state['xr_n'])
        tr_sum_n = sum(state['tr_n'])
        xr_sum_o = sum(state['xr_o'])
        tr_sum_o = sum(state['tr_o'])

        if tr_sum_m == 0 or tr_sum_n == 0 or tr_sum_o == 0:
            return None

        xrm = xr_sum_m / tr_sum_m
        xrn = xr_sum_n / tr_sum_n
        xro = xr_sum_o / tr_sum_o

        # Calculate UOS
        numerator = xrm * self.n * self.o + xrn * self.m * self.o + xro * self.m * self.n
        denominator = self.m * self.n + self.m * self.o + self.n * self.o

        return 100 * numerator / denominator
