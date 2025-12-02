#!/usr/bin/env python3
"""
BollingV4因子 - 价格相对于布林带的位置（标准化）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BollingV4Factor(BaseFactor):
    """
    BollingV4因子

    原理：
    - ma = MA(close, n)
    - std = STD(close, n)
    - upper = ma + 1.0 * std
    - lower = ma - 1.0 * std
    - 如果 close 在上下轨之间，distance = 0
    - 如果 close > upper，distance = close - upper
    - 如果 close < lower，distance = close - lower
    - factor = distance / (std + eps)

    因子特征：
    - 衡量价格偏离布林带的程度
    - 使用1.0倍标准差作为布林带宽度
    - 在布林带内部时值为0
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        BollingV4增量计算
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['prices'].append(current_price)

        # 需要至少period个数据点
        if len(state['prices']) < self.period:
            return None

        # 计算均值和标准差
        prices_array = np.array(state['prices'])
        ma = np.mean(prices_array)
        std = np.std(prices_array, ddof=0)

        # 计算上下轨
        upper = ma + 1.0 * std
        lower = ma - 1.0 * std

        # 计算distance
        if current_price <= upper and current_price >= lower:
            distance = 0.0
        elif current_price > upper:
            distance = current_price - upper
        else:  # current_price < lower
            distance = current_price - lower

        # 计算因子值
        eps = 1e-9
        result = distance / (std + eps)

        return result

    def __str__(self) -> str:
        return f"BollingV4({self.period})"
