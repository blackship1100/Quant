#!/usr/bin/env python3
"""
Pos因子 - 收益率位置指标

原始公式:
ref = close.shift(n)
price = (close - ref) / ref
min_price = price.rolling(n).min()
max_price = price.rolling(n).max()
factor = (price - min_price) / (max_price - min_price)

特征:
- 衡量当前n期收益率在历史收益率范围中的位置
- 0-1归一化
- 类似于随机指标思想
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PosFactor(BaseFactor):
    """
    Pos因子 - 收益率位置指标

    计算逻辑:
    1. 计算n期收益率 price = (close - close_n) / close_n
    2. 计算收益率的n期最小值和最大值
    3. factor = (price - min) / (max - min)

    参数:
    - period: 滚动窗口周期，默认100
    """

    def __init__(self, name: str, period: int = 100, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Pos因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'price_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新close队列
        state['close_queue'].append(close)

        # 需要足够的数据
        if len(state['close_queue']) < self.period + 1:
            return None

        # 计算n期收益率
        ref = state['close_queue'][0]
        price = (close - ref) / (ref + self.eps)
        state['price_queue'].append(price)

        # 需要足够的price数据
        if len(state['price_queue']) < self.period:
            return None

        # 计算price的最小值和最大值
        min_price = min(state['price_queue'])
        max_price = max(state['price_queue'])

        # 计算因子值
        if abs(max_price - min_price) < self.eps:
            result = 0.5
        else:
            result = (price - min_price) / (max_price - min_price + self.eps)

        return result

    def __str__(self) -> str:
        return f"Pos({self.period})"
