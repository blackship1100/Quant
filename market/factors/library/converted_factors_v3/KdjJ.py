#!/usr/bin/env python3
"""
KdjJ因子 - KDJ的J线

原始实现逻辑：
RSV = (CLOSE - MIN(LOW, N)) / (MAX(HIGH, N) - MIN(LOW, N)) * 100
K = EMA(RSV, com=2)
D = EMA(K, com=2)
J = 3*K - 2*D
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KdjJFactor(BaseFactor):
    """
    KdjJ因子 - KDJ的J线

    原理：
    RSV = (CLOSE - MIN(LOW, N)) / (MAX(HIGH, N) - MIN(LOW, N)) * 100
    K = EMA(RSV, alpha=1/3)
    D = EMA(K, alpha=1/3)
    J = 3*K - 2*D

    因子特征：
    - J线是K和D的加权，最敏感
    - J可能超出0-100范围
    - J > 100: 严重超买
    - J < 0: 严重超卖
    - J线领先于K和D线
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 1.0 / 3.0

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """KdjJ增量计算"""
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'k_value': None,
                'd_value': None,
            }
            return None

        state = self._states[symbol]

        state['highs'].append(current_high)
        state['lows'].append(current_low)

        if len(state['highs']) < self.period:
            return None

        max_high = max(state['highs'])
        min_low = min(state['lows'])

        if abs(max_high - min_low) < 1e-8:
            rsv = 50.0
        else:
            rsv = (current_close - min_low) / (max_high - min_low) * 100.0

        if state['k_value'] is None:
            state['k_value'] = rsv
        else:
            state['k_value'] = self.alpha * rsv + (1 - self.alpha) * state['k_value']

        if state['d_value'] is None:
            state['d_value'] = state['k_value']
        else:
            state['d_value'] = self.alpha * state['k_value'] + (1 - self.alpha) * state['d_value']

        j_value = 3 * state['k_value'] - 2 * state['d_value']

        return float(j_value)

    def reset(self):
        self._states.clear()
