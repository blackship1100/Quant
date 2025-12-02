#!/usr/bin/env python3
"""Qstick因子 - QStick指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class QstickFactor(BaseFactor):
    """
    Qstick因子 - QStick指标

    原理：
    Qstick = MA(CLOSE - OPEN, N)
    因子值 = (CLOSE - OPEN) / Qstick - 1

    反映股价趋势的方向和强度
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        open_price = market_data.open

        if symbol not in self._states:
            self._states[symbol] = {
                'cl_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        cl = close - open_price
        state['cl_window'].append(cl)

        if len(state['cl_window']) < self.period:
            return None

        # Qstick = MA(CLOSE - OPEN, N)
        qstick = sum(state['cl_window']) / len(state['cl_window'])

        if abs(qstick) < 1e-9:
            return None

        return cl / qstick - 1

    def reset(self):
        self._states.clear()
