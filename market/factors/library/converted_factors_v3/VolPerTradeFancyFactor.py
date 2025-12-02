#!/usr/bin/env python3
"""
VolPerTradeFancy因子 - 平均每笔成交量
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VolPerTradeFancyFactor(BaseFactor):
    """
    VolPerTradeFancy因子 - 平均每笔成交量

    公式：
    factor = sum(quote_volume, n) / sum(trade_num, n)
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        quote_volume = market_data.quote_volume
        trade_num = market_data.trade_num

        if symbol not in self._states:
            self._states[symbol] = {
                'quote_volume_window': deque(maxlen=self.period),
                'trade_num_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]
        state['quote_volume_window'].append(quote_volume)
        state['trade_num_window'].append(trade_num)
        state['count'] += 1

        if state['count'] < self.period:
            total_qv = sum(state['quote_volume_window'])
            total_tn = sum(state['trade_num_window'])
            if total_tn == 0:
                return None
            return total_qv / total_tn

        # Calculate sums
        total_qv = sum(state['quote_volume_window'])
        total_tn = sum(state['trade_num_window'])

        if total_tn == 0:
            return None

        return total_qv / total_tn
