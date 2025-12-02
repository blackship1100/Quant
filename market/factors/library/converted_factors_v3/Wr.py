#!/usr/bin/env python3
"""
Wr因子 - 威廉指标

原始实现逻辑：
HIGH_N = MAX(HIGH, n)
LOW_N = MIN(LOW, n)
WR = 100 * (HIGH_N - CLOSE) / (HIGH_N - LOW_N)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class WrFactor(BaseFactor):
    """
    Wr因子 - 威廉指标 (Williams %R)

    原理：
    HIGH_N = MAX(HIGH, N)
    LOW_N = MIN(LOW, N)
    WR = 100 * (HIGH_N - CLOSE) / (HIGH_N - LOW_N)

    因子特征：
    - 范围：0-100
    - WR < 20: 超买状态
    - WR > 80: 超卖状态
    - WR上穿80：买入信号
    - WR下穿20：卖出信号
    - 实际上是100 - RSV (KDJ中的RSV)
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Wr增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]

        state['highs'].append(market_data.high)
        state['lows'].append(market_data.low)

        if len(state['highs']) < self.period:
            return None

        max_high = max(state['highs'])
        min_low = min(state['lows'])

        if abs(max_high - min_low) < 1e-8:
            return 50.0

        wr = 100.0 * (max_high - market_data.close) / (max_high - min_low)

        return float(wr)

    def reset(self):
        self._states.clear()
