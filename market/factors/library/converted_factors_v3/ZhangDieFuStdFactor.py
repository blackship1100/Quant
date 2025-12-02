#!/usr/bin/env python3
"""
ZhangDieFuStd因子 - 涨跌幅标准差
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ZhangDieFuStdFactor(BaseFactor):
    """
    ZhangDieFuStd因子 - 涨跌幅标准差

    公式：
    change = close.pct_change()
    factor = std(change, n)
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
                'change_window': deque(maxlen=self.period),
                'count': 0
            }
            return None

        state = self._states[symbol]
        prev_close = state['prev_close']

        # Calculate change
        if prev_close == 0:
            change = 0
        else:
            change = close / prev_close - 1

        state['change_window'].append(change)
        state['prev_close'] = close
        state['count'] += 1

        if state['count'] < self.period:
            return None

        # Calculate std
        change_list = list(state['change_window'])
        mean = sum(change_list) / len(change_list)
        variance = sum((x - mean) ** 2 for x in change_list) / len(change_list)
        std = variance ** 0.5

        return std
