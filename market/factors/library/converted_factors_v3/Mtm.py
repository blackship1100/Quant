#!/usr/bin/env python3
"""
Mtm因子 - 动量指标

原始实现逻辑：
Mtm = (CLOSE / CLOSE_n - 1) * 100
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmFactor(BaseFactor):
    """
    Mtm因子 - 价格动量指标

    原理：
    Mtm = (CLOSE / CLOSE_N - 1) * 100

    因子特征：
    - 衡量N周期价格变化
    - 正值：价格上涨
    - 负值：价格下跌
    - 绝对值越大，动量越强
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Mtm增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period + 1),
            }
            return None

        state = self._states[symbol]

        state['closes'].append(market_data.close)

        if len(state['closes']) < self.period + 1:
            return None

        close_n_periods_ago = state['closes'][0]

        if abs(close_n_periods_ago) < 1e-8:
            return 0.0

        result = (market_data.close / close_n_periods_ago - 1.0) * 100.0

        return float(result)

    def reset(self):
        self._states.clear()
