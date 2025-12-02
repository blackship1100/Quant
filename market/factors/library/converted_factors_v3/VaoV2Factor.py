#!/usr/bin/env python3
"""
VaoV2因子 - VAO因子V2版本
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VaoV2Factor(BaseFactor):
    """
    VaoV2因子 - VAO因子V2版本

    公式：
    与Vao相同计算VAO和VAO_2
    factor = VAO / VAO_2 - 1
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

        if vao_2 == 0:
            return 0.0

        return vao / vao_2 - 1
