#!/usr/bin/env python3
"""
QuanlityPriceCorr因子 - 价格与成交额相关性

原始公式:
factor = close.rolling(n).corr(quote_volume)

特征:
- 价格与成交额的滚动相关系数
- 衡量量价关系
- 值域[-1, 1]
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class QuanlityPriceCorrFactor(BaseFactor):
    """
    QuanlityPriceCorr因子 - 价格与成交额相关性

    计算逻辑:
    1. 收集最近n个close和quote_volume
    2. 计算皮尔逊相关系数
    3. corr = cov(x,y) / (std(x) * std(y))

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算QuanlityPriceCorr因子"""
        close = market_data.close
        quote_volume = market_data.quote_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'quote_volume_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['close_queue'].append(close)
        state['quote_volume_queue'].append(quote_volume)

        # 需要足够的数据
        if len(state['close_queue']) < self.period:
            return None

        # 转为列表计算
        close_list = list(state['close_queue'])
        volume_list = list(state['quote_volume_queue'])

        # 计算均值
        close_mean = sum(close_list) / len(close_list)
        volume_mean = sum(volume_list) / len(volume_list)

        # 计算协方差和标准差
        cov = sum((close_list[i] - close_mean) * (volume_list[i] - volume_mean)
                  for i in range(len(close_list))) / len(close_list)

        close_var = sum((x - close_mean) ** 2 for x in close_list) / len(close_list)
        volume_var = sum((x - volume_mean) ** 2 for x in volume_list) / len(volume_list)

        close_std = close_var ** 0.5
        volume_std = volume_var ** 0.5

        # 计算相关系数
        if close_std < self.eps or volume_std < self.eps:
            result = 0.0
        else:
            result = cov / (close_std * volume_std + self.eps)

        return result

    def __str__(self) -> str:
        return f"QuanlityPriceCorr({self.period})"
