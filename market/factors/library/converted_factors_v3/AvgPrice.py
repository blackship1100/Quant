#!/usr/bin/env python3
"""
AvgPrice因子 - Average Price Normalized (平均价格归一化)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AvgPriceFactor(BaseFactor):
    """
    AvgPrice因子

    原始公式:
    price = SUM(quote_volume, N) / SUM(volume, N)
    Factor = (price - MIN(price, N)) / (MAX(price, N) - MIN(price, N))

    实现说明:
    计算N期平均成交价格，然后在滑动窗口内归一化到[0,1]
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        volume = market_data.volume
        quote_volume = market_data.quote_volume

        if volume is None or quote_volume is None or volume <= 0:
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'volume_sum': 0.0,
                'quote_volume_sum': 0.0,
                'volume_history': deque(maxlen=self.period),
                'quote_volume_history': deque(maxlen=self.period),
                'price_history': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新滚动和
        state['volume_history'].append(volume)
        state['quote_volume_history'].append(quote_volume)

        if len(state['volume_history']) < self.period:
            return None

        # 计算平均价格
        volume_sum = sum(state['volume_history'])
        quote_volume_sum = sum(state['quote_volume_history'])

        if volume_sum == 0:
            return None

        price = quote_volume_sum / volume_sum

        # 添加到价格历史
        state['price_history'].append(price)

        if len(state['price_history']) < self.period:
            return None

        # 归一化
        min_price = min(state['price_history'])
        max_price = max(state['price_history'])

        if max_price == min_price:
            return 0.5

        normalized = (price - min_price) / (max_price - min_price)

        return normalized

    def reset(self):
        """重置状态"""
        self._states.clear()
