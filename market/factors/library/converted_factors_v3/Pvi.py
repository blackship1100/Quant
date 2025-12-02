#!/usr/bin/env python3
"""Pvi因子 - Positive Volume Index正成交量指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class PviFactor(BaseFactor):
    """
    Pvi因子 - 正成交量指标

    原理：
    PVI_INC = IF(VOLUME > VOLUME[1], (CLOSE - CLOSE[1]) / CLOSE, 0)
    PVI = CUM_SUM(PVI_INC)
    PVI_MA = MA(PVI, N)

    识别价涨量增的市场（散户主导）
    """

    def __init__(self, name: str, period: int = 40, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': close,
                'prev_volume': volume,
                'pvi': 0.0,
                'pvi_window': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # PVI_INC
        if volume > state['prev_volume']:
            pvi_inc = (close - state['prev_close']) / (close + 1e-9)
        else:
            pvi_inc = 0.0

        # PVI累积求和
        pvi = state['pvi'] + pvi_inc
        state['pvi'] = pvi
        state['pvi_window'].append(pvi)

        state['prev_close'] = close
        state['prev_volume'] = volume

        if len(state['pvi_window']) < self.period:
            return None

        # PVI_MA
        pvi_ma = sum(state['pvi_window']) / len(state['pvi_window'])

        return pvi_ma

    def reset(self):
        self._states.clear()
