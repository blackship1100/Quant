#!/usr/bin/env python3
"""Force因子 - 力度指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ForceFactor(BaseFactor):
    """
    Force因子 - 力度指标

    原理：
    Force = Volume * (Close - Close[1])
    因子值 = Force / MA(Force, N)

    衡量价格变动的力度，结合成交量和价格变化
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        volume = market_data.quote_volume

        if symbol not in self._states:
            self._states[symbol] = {
                'force_window': deque(maxlen=self.period),
                'prev_close': close
            }
            return None

        state = self._states[symbol]
        prev_close = state['prev_close']

        # Force = Volume * (Close - Close[1])
        force = volume * (close - prev_close)

        state['force_window'].append(force)
        state['prev_close'] = close

        if len(state['force_window']) < self.period:
            return None

        # MA(Force, N)
        ma_force = sum(state['force_window']) / len(state['force_window'])

        if abs(ma_force) < 1e-9:
            return None

        return force / ma_force

    def reset(self):
        self._states.clear()
