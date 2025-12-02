#!/usr/bin/env python3
"""
HmaSignal因子 - High Moving Average信号
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class HmaSignalFactor(BaseFactor):
    """
    HmaSignal因子 - High Moving Average信号

    原理：
    - HMA = MA(HIGH, N)
    - Signal = HIGH - HMA

    因子特征：
    - 最高价与其移动平均的差值
    - 简单突破信号
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        HmaSignal实时计算
        """
        high = market_data.high

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period)
            }
            self._states[symbol]['high_queue'].append(high)
            return None

        state = self._states[symbol]

        # 更新队列
        state['high_queue'].append(high)

        # 需要足够数据
        if len(state['high_queue']) < self.period:
            return None

        # 计算HMA
        hma = np.mean(state['high_queue'])

        # 计算信号
        signal = high - hma

        return signal

    def __str__(self) -> str:
        return f"HmaSignal({self.period})"
