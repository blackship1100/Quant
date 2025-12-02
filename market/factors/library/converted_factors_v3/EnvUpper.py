#!/usr/bin/env python3
"""EnvUpper因子 - Envelope包络线上轨"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class EnvUpperFactor(BaseFactor):
    """
    EnvUpper因子 - 包络线上轨指标

    原理：
    UPPER = (1 + 0.05) * MA(CLOSE, N)
    因子值归一化到[0,1]
    """

    def __init__(self, name: str, period: int = 25, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period),
                'upper_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['close_window'].append(close)

        if len(state['close_window']) < self.period:
            return None

        # UPPER = 1.05 * MA(CLOSE, N)
        ma = sum(state['close_window']) / len(state['close_window'])
        upper = 1.05 * ma

        state['upper_window'].append(upper)

        if len(state['upper_window']) < self.period:
            return None

        # 归一化到[0,1]
        min_val = min(state['upper_window'])
        max_val = max(state['upper_window'])

        if max_val - min_val < 1e-9:
            return 0.5

        return (upper - min_val) / (max_val - min_val + 1e-9)

    def reset(self):
        self._states.clear()
