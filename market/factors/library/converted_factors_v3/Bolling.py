#!/usr/bin/env python3
"""
Bolling因子 - 布林带距离指标
收盘价到布林带的距离（标准化）
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BollingFactor(BaseFactor):
    """Bolling因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算Bolling因子

        公式:
        MA = MEAN(CLOSE, N)
        STD = STD(CLOSE, N)
        UPPER = MA + 1.0 * STD
        LOWER = MA - 1.0 * STD
        DISTANCE = IF(CLOSE > UPPER, CLOSE - UPPER, IF(CLOSE < LOWER, CLOSE - LOWER, 0))
        BOLLING = DISTANCE / STD
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        close = market_data.close

        state['close_queue'].append(close)

        if len(state['close_queue']) < self.period:
            return None

        # 计算均值和标准差
        queue_list = list(state['close_queue'])
        ma = sum(queue_list) / len(queue_list)
        variance = sum((x - ma) ** 2 for x in queue_list) / len(queue_list)
        std = variance ** 0.5

        if std < 1e-9:
            return 0.0

        # 计算布林带上下轨
        upper = ma + 1.0 * std
        lower = ma - 1.0 * std

        # 计算距离
        if close > upper:
            distance = close - upper
        elif close < lower:
            distance = close - lower
        else:
            distance = 0.0

        # 标准化距离
        return distance / std

    def reset(self):
        """重置状态"""
        self._states.clear()
