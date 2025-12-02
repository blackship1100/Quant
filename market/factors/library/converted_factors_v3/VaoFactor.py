#!/usr/bin/env python3
"""
Vao因子 - Volume Accumulation Oscillator
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VaoFactor(BaseFactor):
    """
    Vao因子 - Volume Accumulation Oscillator

    公式：
    WV = volume * (close - 0.5 * high - 0.5 * low)
    VAO = WV + WV.shift(1)
    VAO_MA1 = MA(VAO, n)
    VAO_MA2 = MA(VAO, 3*n)
    VAO_2 = VAO_MA1 - VAO_MA2
    factor = VAO_2 / MA(VAO_2, n)
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period2 = 3 * period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low
        volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'prev_wv': None,
                'vao_window': deque(maxlen=self.period2),
                'vao2_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]

        # Calculate WV
        wv = volume * (close - 0.5 * high - 0.5 * low)

        if state['prev_wv'] is None:
            state['prev_wv'] = wv
            state['count'] += 1
            return None

        # VAO
        vao = wv + state['prev_wv']
        state['vao_window'].append(vao)
        state['prev_wv'] = wv
        state['count'] += 1

        if state['count'] < self.period2:
            return None

        # VAO_MA1 and VAO_MA2
        vao_list = list(state['vao_window'])
        vao_ma1 = sum(vao_list[-self.period:]) / self.period
        vao_ma2 = sum(vao_list) / len(vao_list)

        # VAO_2
        vao_2 = vao_ma1 - vao_ma2
        state['vao2_window'].append(vao_2)

        if len(state['vao2_window']) < self.period:
            return None

        # Mean of VAO_2
        vao2_mean = sum(state['vao2_window']) / len(state['vao2_window'])

        if vao2_mean == 0:
            return 0.0

        return vao_2 / vao2_mean
