#!/usr/bin/env python3
"""EnvLower因子 - Envelope包络线下轨"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class EnvLowerFactor(BaseFactor):
    """
    EnvLower因子 - 包络线下轨指标

    原理：
    LOWER = (1 - 0.05) * MA(CLOSE, N)
    因子值归一化到[0,1]

    包络线通过将移动平均线上下平移一定百分比（0.05）构造上下轨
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
                'lower_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['close_window'].append(close)

        if len(state['close_window']) < self.period:
            return None

        # LOWER = 0.95 * MA(CLOSE, N)
        ma = sum(state['close_window']) / len(state['close_window'])
        lower = 0.95 * ma

        state['lower_window'].append(lower)

        if len(state['lower_window']) < self.period:
            return None

        # 归一化到[0,1]
        min_val = min(state['lower_window'])
        max_val = max(state['lower_window'])

        if max_val - min_val < 1e-9:
            return 0.5

        return (lower - min_val) / (max_val - min_val + 1e-9)

    def reset(self):
        self._states.clear()
