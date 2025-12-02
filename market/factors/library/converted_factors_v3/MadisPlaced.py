#!/usr/bin/env python3
"""MadisPlaced因子 - MA Displaced指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MadisPlacedFactor(BaseFactor):
    """
    MadisPlaced因子 - 位移移动平均线

    原理：
    MA_CLOSE = MA(CLOSE, 2*N)
    MADisplaced = REF(MA_CLOSE, N)
    因子值 = CLOSE / MADisplaced - 1

    将移动平均线向前移动N个周期
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.ma_period = 2 * period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.ma_period),
                'ma_history': deque(maxlen=self.period + 1)
            }

        state = self._states[symbol]
        state['close_window'].append(close)

        if len(state['close_window']) < self.ma_period:
            return None

        # MA(CLOSE, 2*N)
        ma = sum(state['close_window']) / len(state['close_window'])
        state['ma_history'].append(ma)

        if len(state['ma_history']) <= self.period:
            return None

        # REF(MA, N)
        ma_displaced = state['ma_history'][0]

        if abs(ma_displaced) < 1e-9:
            return None

        return close / ma_displaced - 1

    def reset(self):
        self._states.clear()
