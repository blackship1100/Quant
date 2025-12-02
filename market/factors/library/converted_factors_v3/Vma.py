#!/usr/bin/env python3
"""
Vma因子 - Variable Moving Average (可变移动平均)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class VmaFactor(BaseFactor):
    """
    Vma因子

    原始公式:
    PRICE = (HIGH + LOW + OPEN + CLOSE) / 4
    VMA = MA(PRICE, N)
    Factor = PRICE / VMA - 1

    实现说明:
    计算四价平均，然后与其移动平均比较
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low
        open_price = market_data.open
        close = market_data.close

        if None in (high, low, open_price, close):
            return None

        # 计算四价平均
        price = (high + low + open_price + close) / 4.0

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'price_history': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['price_history'].append(price)

        if len(state['price_history']) < self.period:
            return None

        # 计算VMA
        vma = sum(state['price_history']) / len(state['price_history'])

        if vma == 0:
            return None

        result = price / vma - 1

        return result

    def reset(self):
        """重置状态"""
        self._states.clear()
