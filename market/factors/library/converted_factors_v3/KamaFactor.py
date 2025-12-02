#!/usr/bin/env python3
"""
Kama因子 - Kaufman's Adaptive Moving Average
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KamaFactor(BaseFactor):
    """
    Kama因子 - Kaufman's Adaptive Moving Average

    原理：
    - DIRECTION = CLOSE - CLOSE.shift(1)
    - VOLATILITY = SUM(ABS(CLOSE - CLOSE.shift(1)), 10N)
    - ER = DIRECTION / VOLATILITY
    - FAST = 2/(N/5+1)
    - SLOW = 2/(3N+1)
    - SMOOTH = ER * (FAST - SLOW) + SLOW
    - COF = SMOOTH * SMOOTH
    - KAMA = COF * CLOSE + (1-COF) * KAMA.shift(1)

    因子特征：
    - 自适应移动平均
    - 根据市场效率调整权重
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.volatility_period = int(10 * period)

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Kama实时计算
        """
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': close,
                'abs_change_queue': deque(maxlen=self.volatility_period),
                'kama': 0.0,
                'count': 0,
                'fast': 2.0 / (self.period / 5 + 1),
                'slow': 2.0 / (3 * self.period + 1)
            }
            return None

        state = self._states[symbol]
        state['count'] += 1

        # 计算DIRECTION和ABS_CHANGE
        direction = close - state['last_close']
        abs_change = abs(direction)

        # 更新队列
        state['abs_change_queue'].append(abs_change)
        state['last_close'] = close

        # 需要足够数据
        if state['count'] < self.period:
            return None

        # 计算VOLATILITY
        volatility = sum(state['abs_change_queue'])

        # 计算ER (Efficiency Ratio)
        eps = 1e-9
        er = direction / (volatility + eps)

        # 计算SMOOTH
        fast = state['fast']
        slow = state['slow']
        smooth = er * (fast - slow) + slow

        # 计算COF
        cof = smooth * smooth

        # 更新KAMA
        if state['count'] == self.period:
            # 第一次初始化KAMA
            state['kama'] = close
        else:
            # 更新KAMA
            state['kama'] = cof * close + (1 - cof) * state['kama']

        return state['kama']

    def __str__(self) -> str:
        return f"Kama({self.period})"
