#!/usr/bin/env python3
"""
BollingWidth因子 - 自适应布林带宽度
基于Z-score的自适应布林带宽度指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BollingWidthFactor(BaseFactor):
    """BollingWidth因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算BollingWidth因子

        公式:
        MEDIAN = MA(CLOSE, N)
        STD = STD(CLOSE, N)
        Z_SCORE = ABS(CLOSE - MEDIAN) / STD
        M = MA(Z_SCORE, N)
        UPPER = MEDIAN + STD * M
        LOWER = MEDIAN - STD * M
        BollingWidth = STD * M * 2 / MEDIAN
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'z_score_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        close = market_data.close

        state['close_queue'].append(close)

        if len(state['close_queue']) < self.period:
            return None

        # 计算median和std
        queue_list = list(state['close_queue'])
        median = sum(queue_list) / len(queue_list)
        variance = sum((x - median) ** 2 for x in queue_list) / len(queue_list)
        std = variance ** 0.5

        if std < 1e-9:
            return 0.0

        # 计算z_score
        z_score = abs(close - median) / std
        state['z_score_queue'].append(z_score)

        if len(state['z_score_queue']) < self.period:
            return None

        # 计算m (z_score的均值)
        m = sum(state['z_score_queue']) / len(state['z_score_queue'])

        # 计算BollingWidth
        if median > 1e-9:
            return (std * m * 2.0) / median

        return None

    def reset(self):
        """重置状态"""
        self._states.clear()
