#!/usr/bin/env python3
"""Mak因子 - MA K线指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MakFactor(BaseFactor):
    """
    Mak因子 - MA变化率指标

    原理：
    MA = MA(CLOSE, 15)
    因子值 = (MA / MA[1] - 1) * 1000

    衡量移动平均线的变化率，放大1000倍
    """

    def __init__(self, name: str, period: int = 15, **params):
        super().__init__(name, period=period, **params)
        self.period = 15  # 固定周期
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period),
                'prev_ma': None
            }

        state = self._states[symbol]
        state['close_window'].append(close)

        if len(state['close_window']) < self.period:
            return None

        ma = sum(state['close_window']) / len(state['close_window'])

        if state['prev_ma'] is None:
            state['prev_ma'] = ma
            return None

        if abs(state['prev_ma']) < 1e-9:
            state['prev_ma'] = ma
            return None

        # (MA / MA[1] - 1) * 1000
        factor_value = (ma / state['prev_ma'] - 1) * 1000
        state['prev_ma'] = ma

        return factor_value

    def reset(self):
        self._states.clear()
