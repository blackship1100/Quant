#!/usr/bin/env python3
"""EnvSignal因子 - Envelope包络线信号"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class EnvSignalFactor(BaseFactor):
    """
    EnvSignal因子 - 包络线信号指标

    原理：
    LOWER = 0.95 * MA(CLOSE, N)
    Signal = (CLOSE - LOWER) / (0.1 * MA(CLOSE, N))

    衡量当前价格相对于下轨的位置
    """

    def __init__(self, name: str, period: int = 25, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['close_window'].append(close)

        if len(state['close_window']) < self.period:
            return None

        ma = sum(state['close_window']) / len(state['close_window'])
        lower = 0.95 * ma
        denominator = 0.1 * ma

        if abs(denominator) < 1e-9:
            return None

        return (close - lower) / denominator

    def reset(self):
        self._states.clear()
