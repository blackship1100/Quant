#!/usr/bin/env python3
"""
AvgPriceToHigh因子 - Average Price to High Ratio (平均价格与最高价比率)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AvgPriceToHighFactor(BaseFactor):
    """
    AvgPriceToHigh因子

    原始公式:
    price = SUM(quote_volume, N) / SUM(volume, N)
    Factor = price / high - 1

    实现说明:
    计算N期平均成交价格与当前最高价的比率
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        volume = market_data.volume
        quote_volume = market_data.quote_volume
        high = market_data.high

        if None in (volume, quote_volume, high) or volume <= 0 or high <= 0:
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'volume_history': deque(maxlen=self.period),
                'quote_volume_history': deque(maxlen=self.period)
            }

        state = self._states[symbol]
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

        result = price / high - 1

        return result

    def reset(self):
        """重置状态"""
        self._states.clear()
