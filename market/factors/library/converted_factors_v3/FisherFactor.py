#!/usr/bin/env python3
"""
Fisher因子 - Fisher Transformation
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FisherFactor(BaseFactor):
    """
    Fisher因子 - Fisher Transformation

    原理：
    - PRICE = (HIGH + LOW) / 2
    - PRICE_CH = 2 * (PRICE - MIN(LOW,N)) / (MAX(HIGH,N) - MIN(LOW,N)) - 0.5
    - PARAM = 1/N
    - PRICE_CHANGE = PARAM * PRICE_CH + (1-PARAM) * PRICE_CHANGE.shift(1)
    - Clip PRICE_CHANGE to [-0.999, 0.999]
    - FISHER = 0.5 * log((1+PRICE_CHANGE) / (1-PRICE_CHANGE))

    因子特征：
    - Fisher变换将价格数据转为类正态分布
    - 减少滞后性
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Fisher实时计算
        """
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'price_change': 0.0,
                'param': 1.0 / self.period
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

        # 计算PRICE
        price = (high + low) / 2.0

        # 计算MIN和MAX
        min_low = min(state['low_queue'])
        max_high = max(state['high_queue'])

        # 计算PRICE_CH
        eps = 1e-9
        price_ch = 2.0 * (price - min_low) / (max_high - low + eps) - 0.5

        # 更新PRICE_CHANGE (EWM with param)
        param = state['param']
        price_change = param * price_ch + (1 - param) * state['price_change']

        # Clip to [-0.999, 0.999]
        price_change = np.clip(price_change, -0.999, 0.999)
        state['price_change'] = price_change

        # 计算Fisher
        fisher = 0.5 * np.log((1 + price_change) / (1 - price_change))

        return fisher

    def __str__(self) -> str:
        return f"Fisher({self.period})"
