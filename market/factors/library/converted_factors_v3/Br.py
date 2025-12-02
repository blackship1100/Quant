#!/usr/bin/env python3
"""
Br因子 - 情绪指标

原始实现逻辑：
v1 = sum(HIGH - CLOSE_1, n)
v2 = sum(CLOSE_1 - LOW, n)
BR = 100 * v1 / v2
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BrFactor(BaseFactor):
    """
    Br因子 - 情绪指标 (Bull-Bear Ratio)

    原理：
    衡量多空力量对比
    V1 = SUM(HIGH - CLOSE_1, N)
    V2 = SUM(CLOSE_1 - LOW, N)
    BR = 100 * V1 / V2

    因子特征：
    - BR > 100: 多头强势
    - BR < 100: 空头强势
    - BR = 100: 多空平衡
    - BR快速上升：买入信号
    - BR快速下降：卖出信号
    """

    def __init__(self, name: str, period: int = 26, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Br增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': None,
                'v1_values': deque(maxlen=self.period),
                'v2_values': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]

        if state['last_close'] is not None:
            v1 = market_data.high - state['last_close']
            v2 = state['last_close'] - market_data.low
            state['v1_values'].append(v1)
            state['v2_values'].append(v2)

        state['last_close'] = market_data.close

        if len(state['v1_values']) < self.period:
            return None

        sum_v1 = sum(state['v1_values'])
        sum_v2 = sum(state['v2_values'])

        if abs(sum_v2) < 1e-8:
            return 100.0

        br = 100.0 * sum_v1 / sum_v2

        return float(br)

    def reset(self):
        self._states.clear()
