#!/usr/bin/env python3
"""
Bolling_fancy因子 - 标准化价格偏离
收盘价到均值的标准化偏离（Z-score）
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BollingFancyFactor(BaseFactor):
    """Bolling_fancy因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算Bolling_fancy因子

        公式:
        MA = MEAN(CLOSE, N)
        STD = STD(CLOSE, N)
        Bolling_fancy = (CLOSE - MA) / STD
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

        # 计算标准化偏离
        return (close - ma) / std

    def reset(self):
        """重置状态"""
        self._states.clear()
