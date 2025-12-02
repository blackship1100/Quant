#!/usr/bin/env python3
"""
BollingV3因子 - 布林带上轨变化率相对于中轨的比值
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BollingV3Factor(BaseFactor):
    """
    BollingV3因子

    原理：
    - median = MA(close, n)
    - std = STD(close, n)
    - upper = median + 0.5 * std
    - factor = (upper - upper_prev) / (median + eps)

    因子特征：
    - 衡量布林带上轨的变化速度
    - 使用0.5倍标准差作为布林带宽度
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        BollingV3增量计算
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=self.period),
                'prev_upper': None
            }

        state = self._states[symbol]
        state['prices'].append(current_price)

        # 需要至少period个数据点
        if len(state['prices']) < self.period:
            return None

        # 计算均值和标准差
        prices_array = np.array(state['prices'])
        median = np.mean(prices_array)
        std = np.std(prices_array, ddof=0)

        # 计算上轨
        upper = median + 0.5 * std

        # 计算因子值
        if state['prev_upper'] is None:
            state['prev_upper'] = upper
            return None

        eps = 1e-9
        result = (upper - state['prev_upper']) / (median + eps)

        # 更新状态
        state['prev_upper'] = upper

        return result

    def __str__(self) -> str:
        return f"BollingV3({self.period})"
