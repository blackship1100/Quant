#!/usr/bin/env python3
"""
PjcDistance因子 - 价格距离均线的偏离度

原始公式:
median = close.rolling(n).mean()
cha = abs(close - median)
ping_jun_cha = cha.rolling(n).mean()
distance = np.where(close > ping_jun_cha, close - ping_jun_cha, 0)
factor = distance / ping_jun_cha - 1

特征:
- 计算价格与均线的平均偏差
- 当价格超过平均偏差时计算距离
- 衡量价格超常偏离程度
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PjcDistanceFactor(BaseFactor):
    """
    PjcDistance因子 - 价格距离均线的偏离度

    计算逻辑:
    1. 计算收盘价n期均线
    2. 计算价格与均线的绝对偏差
    3. 计算平均偏差
    4. 若close > 平均偏差，distance = close - 平均偏差，否则为0
    5. factor = distance / 平均偏差 - 1

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算PjcDistance因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'deviation_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新close队列
        state['close_queue'].append(close)

        # 需要足够的数据
        if len(state['close_queue']) < self.period:
            return None

        # 计算均线
        median = sum(state['close_queue']) / len(state['close_queue'])

        # 计算偏差
        cha = abs(close - median)
        state['deviation_queue'].append(cha)

        # 需要足够的偏差数据
        if len(state['deviation_queue']) < self.period:
            return None

        # 计算平均偏差
        ping_jun_cha = sum(state['deviation_queue']) / len(state['deviation_queue'])

        # 计算distance
        if close > ping_jun_cha:
            distance = close - ping_jun_cha
        else:
            distance = 0.0

        # 计算因子值
        result = distance / (ping_jun_cha + self.eps) - 1.0

        return result

    def __str__(self) -> str:
        return f"PjcDistance({self.period})"
