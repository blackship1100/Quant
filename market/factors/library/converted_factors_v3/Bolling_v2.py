#!/usr/bin/env python3
"""
Bolling_v2因子 - 布林带宽度比

原始实现逻辑：
MEDIAN = MA(CLOSE, n)
STD = STD(CLOSE, n)
UPPER = MEDIAN + 0.5 * STD
LOWER = MEDIAN - 0.5 * STD
Bolling_v2 = (UPPER - LOWER) / MEDIAN
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Bolling_v2Factor(BaseFactor):
    """
    Bolling_v2因子 - 布林带宽度比率

    原理：
    计算布林带的相对宽度
    MEDIAN = MA(CLOSE, N)
    STD = STD(CLOSE, N)
    UPPER = MEDIAN + 0.5 * STD
    LOWER = MEDIAN - 0.5 * STD
    Bolling_v2 = (UPPER - LOWER) / MEDIAN = STD / MEDIAN

    因子特征：
    - 衡量价格波动性相对于价格水平的大小
    - 值越大，波动性越高
    - 值越小，波动性越低
    - 可用于判断市场是否即将出现大波动
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Bolling_v2增量计算"""
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]

        state['closes'].append(current_close)

        if len(state['closes']) < self.period:
            return None

        closes_list = list(state['closes'])
        median = sum(closes_list) / len(closes_list)
        variance = sum((x - median) ** 2 for x in closes_list) / len(closes_list)
        std = variance ** 0.5

        if abs(median) < 1e-8:
            return 0.0

        # (UPPER - LOWER) / MEDIAN = (MEDIAN + 0.5*STD - MEDIAN + 0.5*STD) / MEDIAN = STD / MEDIAN
        result = std / median

        return float(result)

    def reset(self):
        self._states.clear()
