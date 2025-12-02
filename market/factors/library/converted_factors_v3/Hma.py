#!/usr/bin/env python3
"""
Hma因子 - 最高价移动平均

原始实现逻辑：
HMA = MA(HIGH, n)
Hma = (HIGH - HMA) / HMA
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class HmaFactor(BaseFactor):
    """
    Hma因子 - 最高价移动平均偏离度

    原理：
    HMA = MA(HIGH, N)
    Hma = (HIGH - HMA) / HMA

    因子特征：
    - 衡量最高价相对其均值的偏离
    - 正值：当前最高价高于平均最高价
    - 负值：当前最高价低于平均最高价
    - 可用于判断价格突破
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Hma增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'highs': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]

        state['highs'].append(market_data.high)

        if len(state['highs']) < self.period:
            return None

        hma = sum(state['highs']) / len(state['highs'])

        if abs(hma) < 1e-8:
            return 0.0

        result = (market_data.high - hma) / hma

        return float(result)

    def reset(self):
        self._states.clear()
