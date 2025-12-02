#!/usr/bin/env python3
"""
Gap因子 - WMA与SMA的差距
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class GapFactor(BaseFactor):
    """
    Gap因子 - WMA与SMA的差距

    原理：
    - MA = SMA(CLOSE, N)
    - WMA = 加权移动平均(CLOSE, N)
    - GAP = WMA - MA
    - Signal = GAP / SUM(ABS(GAP), N)

    因子特征：
    - 测量加权和简单移动平均的差异
    - 归一化处理
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Gap实时计算
        """
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'gap_queue': deque(maxlen=self.period)
            }
            self._states[symbol]['close_queue'].append(close)
            return None

        state = self._states[symbol]

        # 更新队列
        state['close_queue'].append(close)

        # 需要足够数据
        if len(state['close_queue']) < self.period:
            return None

        # 计算SMA
        ma = np.mean(state['close_queue'])

        # 计算WMA (线性加权移动平均)
        weights = np.arange(1, self.period + 1)
        wma = np.average(list(state['close_queue']), weights=weights)

        # 计算GAP
        gap = wma - ma
        state['gap_queue'].append(gap)

        # 计算信号
        eps = 1e-9
        abs_gap_sum = sum(abs(g) for g in state['gap_queue'])
        signal = gap / (abs_gap_sum + eps)

        return signal

    def __str__(self) -> str:
        return f"Gap({self.period})"
