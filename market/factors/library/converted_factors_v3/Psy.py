#!/usr/bin/env python3
"""
Psy因子 - 心理线指标

原始实现逻辑：
P = 1 if CLOSE > CLOSE_1 else 0
PSY = sum(P, n) / n * 100
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class PsyFactor(BaseFactor):
    """
    Psy因子 - 心理线指标 (Psychological Line)

    原理：
    统计N周期内价格上涨的天数占比
    P = 1 if CLOSE > CLOSE_1 else 0
    PSY = SUM(P, N) / N * 100

    因子特征：
    - 范围：0-100
    - PSY > 75: 超买
    - PSY < 25: 超卖
    - PSY = 50: 多空平衡
    - 反映市场心理状态
    """

    def __init__(self, name: str, period: int = 12, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Psy增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': None,
                'up_days': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]

        if state['last_close'] is not None:
            p = 1 if market_data.close > state['last_close'] else 0
            state['up_days'].append(p)

        state['last_close'] = market_data.close

        if len(state['up_days']) < self.period:
            return None

        psy = sum(state['up_days']) / self.period * 100.0

        return float(psy)

    def reset(self):
        self._states.clear()
