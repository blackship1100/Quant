#!/usr/bin/env python3
"""
Emv因子 - 简易波动指标（Ease of Movement）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class EmvFactor(BaseFactor):
    """
    Emv因子

    原理：
    - mpm = (high + low) / 2 - (high_prev + low_prev) / 2
    - v_divisor = MA(volume, n)
    - br = volume / v_divisor / (high - low + eps)
    - factor = mpm / (br + eps)

    因子特征：
    - 衡量价格移动的容易程度
    - 结合价格变化和成交量
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Emv增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'volumes': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['volumes'].append(market_data.volume)

        # 第一次调用，只记录价格
        if state['prev_high'] is None:
            state['prev_high'] = market_data.high
            state['prev_low'] = market_data.low
            return None

        # 计算mpm
        mpm = ((market_data.high + market_data.low) / 2 -
               (state['prev_high'] + state['prev_low']) / 2)

        state['prev_high'] = market_data.high
        state['prev_low'] = market_data.low

        # 需要至少period个数据点
        if len(state['volumes']) < self.period:
            return None

        # 计算v_divisor
        v_divisor = np.mean(state['volumes'])

        # 计算br
        eps = 1e-9
        high_low = market_data.high - market_data.low
        br = market_data.volume / v_divisor / (high_low + eps) if v_divisor != 0 else 0

        # 计算因子值
        result = mpm / (br + eps)

        return result

    def __str__(self) -> str:
        return f"Emv({self.period})"
