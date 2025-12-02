#!/usr/bin/env python3
"""
Fisher_v3因子 - Fisher Transformation v3
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FisherV3Factor(BaseFactor):
    """
    Fisher_v3因子 - Fisher Transformation v3

    原理：
    - PRICE = (HIGH + LOW) / 2
    - PARAM = 0.33
    - PRICE_CH = PARAM * 2 * ((PRICE - MIN(LOW,N)) / (MAX(HIGH,N) - MIN(LOW,N)) - 0.5)
    - PRICE_CHANGE = PRICE_CH + (1-PARAM) * PRICE_CH.shift(1)
    - Clip PRICE_CHANGE to [-0.999, 0.999]
    - PRICE_CHANGE = 0.3 * PRICE_CHANGE + 0.7 * PRICE_CHANGE.shift(1)
    - FISHER = 0.5 * PRICE_CHANGE.shift(1) + 0.5 * log((1+PRICE_CHANGE)/(1-PRICE_CHANGE))

    因子特征：
    - PARAM=0.33固定参数
    - 完整的Fisher变换
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Fisher_v3实时计算
        """
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'last_price_ch': 0.0,
                'last_price_change_raw': 0.0,
                'last_price_change': 0.0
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

        # 计算PRICE_CH with PARAM=0.33
        param = 0.33
        eps = 1e-9
        price_ch = param * 2.0 * ((price - min_low) / (max_high - min_low + eps) - 0.5)

        # 计算PRICE_CHANGE (第一步)
        price_change_raw = price_ch + (1 - param) * state['last_price_ch']

        # Clip to [-0.999, 0.999]
        price_change_raw = np.clip(price_change_raw, -0.999, 0.999)

        # 第二步平滑: 0.3 * current + 0.7 * previous
        price_change = 0.3 * price_change_raw + 0.7 * state['last_price_change_raw']

        # 计算FISHER = 0.5 * PRICE_CHANGE.shift(1) + 0.5 * log((1+PRICE_CHANGE)/(1-PRICE_CHANGE))
        fisher = 0.5 * state['last_price_change'] + 0.5 * np.log((1 + price_change) / (1 - price_change))

        # 更新状态
        state['last_price_ch'] = price_ch
        state['last_price_change_raw'] = price_change_raw
        state['last_price_change'] = price_change

        return fisher

    def __str__(self) -> str:
        return f"FisherV3({self.period})"
