#!/usr/bin/env python3
"""Rmi因子 - Relative Momentum Index相对动量指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RmiFactor(BaseFactor):
    """
    Rmi因子 - 相对动量指标

    原理：
    RMI = SMA(MAX(CLOSE - CLOSE[4], 0), N) / SMA(ABS(CLOSE - CLOSE[1]), N) * 100

    与RSI类似，但使用4期前的价格差而不是1期
    """

    def __init__(self, name: str, period: int = 7, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'close_history': deque(maxlen=5),
                'max_window': deque(maxlen=self.period),
                'abs_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['close_history'].append(close)

        if len(state['close_history']) < 5:
            return None

        # MAX(CLOSE - CLOSE[4], 0)
        max_close = max(close - state['close_history'][0], 0)

        # ABS(CLOSE - CLOSE[1])
        abs_close = abs(close - state['close_history'][-2])

        state['max_window'].append(max_close)
        state['abs_window'].append(abs_close)

        if len(state['max_window']) < self.period:
            return None

        sma1 = sum(state['max_window']) / len(state['max_window'])
        sma2 = sum(state['abs_window']) / len(state['abs_window'])

        if sma2 < 1e-9:
            return 100.0

        return sma1 / sma2 * 100.0

    def reset(self):
        self._states.clear()
