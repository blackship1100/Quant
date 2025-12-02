#!/usr/bin/env python3
"""
UpNumFancy因子 - 上涨分钟数统计
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class UpNumFancyFactor(BaseFactor):
    """
    UpNumFancy因子 - 过去n分钟有多少分钟是上涨的

    公式：
    ret_sign = close.pct_change() > 0
    factor = sum(ret_sign, n)
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': close,
                'up_window': deque(maxlen=self.period),
                'count': 0
            }
            return None

        state = self._states[symbol]
        prev_close = state['prev_close']

        # Check if up
        is_up = 1 if close > prev_close else 0
        state['up_window'].append(is_up)

        state['prev_close'] = close
        state['count'] += 1

        if state['count'] < self.period:
            return float(sum(state['up_window']))

        return float(sum(state['up_window']))
