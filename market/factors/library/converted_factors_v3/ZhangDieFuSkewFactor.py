#!/usr/bin/env python3
"""
ZhangDieFuSkew因子 - 涨跌幅偏度
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class ZhangDieFuSkewFactor(BaseFactor):
    """
    ZhangDieFuSkew因子 - 涨跌幅偏度

    公式：
    change = close.pct_change()
    factor = skew(change, n)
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

        # Calculate skewness
        change_list = list(state['change_window'])
        n = len(change_list)
        mean = sum(change_list) / n

        # Calculate variance and std
        variance = sum((x - mean) ** 2 for x in change_list) / n
        std = variance ** 0.5

        if std == 0:
            return 0.0

        # Calculate skewness
        m3 = sum((x - mean) ** 3 for x in change_list) / n
        skewness = m3 / (std ** 3)

        return skewness
