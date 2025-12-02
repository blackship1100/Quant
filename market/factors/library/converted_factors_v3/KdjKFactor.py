#!/usr/bin/env python3
"""
KdjK因子 - KDJ指标的K值
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KdjKFactor(BaseFactor):
    """
    KdjK因子 - KDJ指标的K值

    原理：
    - LOW_N = MIN(LOW, N)
    - HIGH_N = MAX(HIGH, N)
    - RSV = (CLOSE - LOW_N) / (HIGH_N - LOW_N) * 100
    - K = EWM(RSV, com=2)

    因子特征：
    - 随机指标K值
    - 使用EWM平滑
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        KdjK实时计算
        """
        high = market_data.high
        low = market_data.low
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'k': 50.0,  # 初始化为中性值
                'alpha': 1.0 / (2 + 1)  # com=2 -> alpha=1/(com+1)
            }
            self._states[symbol]['high_queue'].append(high)
            self._states[symbol]['low_queue'].append(low)
            return None

        state = self._states[symbol]

        # 更新队列
        state['high_queue'].append(high)
        state['low_queue'].append(low)

        # 需要足够数据
        if len(state['high_queue']) < self.period:
            return None

        # 计算RSV
        low_n = min(state['low_queue'])
        high_n = max(state['high_queue'])
        eps = 1e-9
        rsv = (close - low_n) / (high_n - low_n + eps) * 100.0

        # 更新K (EWM with com=2)
        alpha = state['alpha']
        state['k'] = alpha * rsv + (1 - alpha) * state['k']

        return state['k']

    def __str__(self) -> str:
        return f"KdjK({self.period})"
