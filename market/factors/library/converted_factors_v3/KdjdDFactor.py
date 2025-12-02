#!/usr/bin/env python3
"""
KdjdD因子 - KDJD指标的D值
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KdjdDFactor(BaseFactor):
    """
    KdjdD因子 - KDJD指标的D值

    原理：
    - LOW_N = MIN(LOW, N)
    - HIGH_N = MAX(HIGH, N)
    - Stochastics = (CLOSE - LOW_N) / (HIGH_N - LOW_N) * 100
    - Stochastics_LOW = MIN(Stochastics, 3N)
    - Stochastics_HIGH = MAX(Stochastics, 3N)
    - Stochastics_DOUBLE = (Stochastics - Stochastics_LOW) / (Stochastics_HIGH - Stochastics_LOW)
    - K = EWM(Stochastics_DOUBLE, com=2)
    - D = EWM(K, com=2)

    因子特征：
    - KDJ的变形
    - 双重随机指标
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period3 = 3 * period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        KdjdD实时计算
        """
        high = market_data.high
        low = market_data.low
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'stochastics_queue': deque(maxlen=self.period3),
                'k': 0.5,  # 初始化为中性值
                'd': 0.5,
                'alpha': 1.0 / (2 + 1)  # com=2 -> alpha=1/(com+1)
            }
            self._states[symbol]['high_queue'].append(high)
            self._states[symbol]['low_queue'].append(low)
            return None

        state = self._states[symbol]

        # 更新队列
        state['high_queue'].append(high)
        state['low_queue'].append(low)

        # 需要足够数据计算Stochastics
        if len(state['high_queue']) < self.period:
            return None

        # 计算Stochastics
        min_low = min(state['low_queue'])
        max_high = max(state['high_queue'])
        eps = 1e-9
        stochastics = (close - min_low) / (max_high - min_low + eps) * 100.0

        # 更新stochastics队列
        state['stochastics_queue'].append(stochastics)

        # 需要足够的stochastics数据
        if len(state['stochastics_queue']) < self.period3:
            return None

        # 计算Stochastics_DOUBLE
        stochastics_low = min(state['stochastics_queue'])
        stochastics_high = max(state['stochastics_queue'])
        stochastics_double = (stochastics - stochastics_low) / (stochastics_high - stochastics_low + eps)

        # 更新K (EWM with com=2)
        alpha = state['alpha']
        state['k'] = alpha * stochastics_double + (1 - alpha) * state['k']

        # 更新D (EWM of K with com=2)
        state['d'] = alpha * state['k'] + (1 - alpha) * state['d']

        return state['d']

    def __str__(self) -> str:
        return f"KdjdD({self.period})"
