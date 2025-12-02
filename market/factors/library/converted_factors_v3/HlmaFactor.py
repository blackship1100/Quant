#!/usr/bin/env python3
"""
Hlma因子 - High/Low Moving Average差值
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class HlmaFactor(BaseFactor):
    """
    Hlma因子 - High/Low Moving Average差值

    原理：
    - HMA = MA(HIGH, N)
    - LMA = MA(LOW, N)
    - HLMA = HMA - LMA
    - HLMA_MEAN = MA(HLMA, N)
    - Signal = HLMA / HLMA_MEAN - 1

    因子特征：
    - 高低价移动平均的差值
    - 去量纲处理
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Hlma实时计算
        """
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'hlma_queue': deque(maxlen=self.period)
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

        # 计算HMA和LMA
        hma = np.mean(state['high_queue'])
        lma = np.mean(state['low_queue'])

        # 计算HLMA
        hlma = hma - lma
        state['hlma_queue'].append(hlma)

        # 需要足够的hlma数据
        if len(state['hlma_queue']) < self.period:
            return None

        # 计算HLMA_MEAN
        hlma_mean = np.mean(state['hlma_queue'])

        # 计算信号 (去量纲)
        eps = 1e-9
        signal = hlma / (hlma_mean + eps) - 1.0

        return signal

    def __str__(self) -> str:
        return f"Hlma({self.period})"
