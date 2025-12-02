#!/usr/bin/env python3
"""
VRA因子 - 波动率与收益率复合因子
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VRAFactor(BaseFactor):
    """
    VRA因子 - 波动率与收益率复合因子

    公式：
    n日均价 = MA(close, n)
    n日标准差 = STD(close, n)
    n日波动率 = n日标准差 / n日均价 * 100
    RC = 100 * ((high - high[n]) / close[n] + (close - close[2*n]) / low[2*n])
    RC_mean = MA(RC, n)
    factor = RC_mean * n日波动率
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=2 * self.period + 1),
                'high_window': deque(maxlen=self.period + 1),
                'low_window': deque(maxlen=2 * self.period + 1),
                'rc_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]
        state['close_window'].append(close)
        state['high_window'].append(high)
        state['low_window'].append(low)
        state['count'] += 1

        if state['count'] < 2 * self.period + 1:
            return None

        # Calculate volatility
        close_list = list(state['close_window'])[-self.period:]
        mean_price = sum(close_list) / len(close_list)
        variance = sum((x - mean_price) ** 2 for x in close_list) / len(close_list)
        std = variance ** 0.5
        volatility = std / mean_price * 100 if mean_price != 0 else 0

        # Calculate RC
        high_list = list(state['high_window'])
        close_list_all = list(state['close_window'])
        low_list = list(state['low_window'])

        high_n = high_list[0]
        close_n = close_list_all[self.period]
        close_2n = close_list_all[0]
        low_2n = low_list[0]

        if close_n == 0 or low_2n == 0:
            return None

        rc = 100 * ((high - high_n) / close_n + (close - close_2n) / low_2n)
        state['rc_window'].append(rc)

        if len(state['rc_window']) < self.period:
            return None

        # RC mean
        rc_mean = sum(state['rc_window']) / len(state['rc_window'])

        return rc_mean * volatility
