#!/usr/bin/env python3
"""Burr因子 - 价格回落回升幅度指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BurrFactor(BaseFactor):
    """
    Burr因子 - 关注上涨时回落和下跌时回升的幅度

    原理：
    - 上涨时(close > open.shift(n)): scores_high = 1 - close / max(high, n)
    - 下跌时(close < open.shift(n)): scores_low = 1 - close / min(low, n)
    - 因子值 = scores_high + scores_low (范围 [-1, 1])
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low
        open_price = market_data.open

        if symbol not in self._states:
            self._states[symbol] = {
                'high_window': deque(maxlen=self.period),
                'low_window': deque(maxlen=self.period),
                'open_window': deque(maxlen=self.period + 1)
            }

        state = self._states[symbol]
        state['high_window'].append(high)
        state['low_window'].append(low)
        state['open_window'].append(open_price)

        if len(state['open_window']) <= self.period:
            return None

        # 获取n期前的open
        open_n = state['open_window'][0]
        max_high = max(state['high_window'])
        min_low = min(state['low_window'])

        scores_high = 0.0
        scores_low = 0.0

        # 只在上涨时关注回落幅度
        if close > open_n:
            scores_high = 1.0 - close / max_high if max_high > 0 else 0.0

        # 只在下跌时关注回升幅度
        if close < open_n:
            scores_low = 1.0 - close / min_low if min_low > 0 else 0.0

        return scores_high + scores_low

    def reset(self):
        self._states.clear()
