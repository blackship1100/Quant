#!/usr/bin/env python3
"""
MtmMeanV8因子 - 动量均值乘以波动率

原始公式:
mtm = close / close.shift(n) - 1
波动 = high.rolling(n).max() / low.rolling(n).min() - 1
factor = mtm.rolling(n).mean() * 波动

特征:
- 结合动量均值和波动率
- 动量与波动的乘积
- 波动率用max/min - 1表示
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmMeanV8Factor(BaseFactor):
    """
    MtmMeanV8因子 - 动量均值乘以波动率

    计算逻辑:
    1. 计算n期动量 mtm = close/close_n - 1
    2. 计算n期波动 = max(high_n)/min(low_n) - 1
    3. factor = mtm均值 * 波动

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmMeanV8因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'mtm_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['close_queue'].append(close)
        state['high_queue'].append(high)
        state['low_queue'].append(low)

        # 需要足够的数据
        if len(state['close_queue']) < self.period + 1:
            return None

        # 计算mtm
        close_n = state['close_queue'][0]
        mtm = close / (close_n + self.eps) - 1.0
        state['mtm_queue'].append(mtm)

        # 需要足够的mtm数据
        if len(state['mtm_queue']) < self.period:
            return None

        # 计算mtm均值
        mtm_mean = sum(state['mtm_queue']) / len(state['mtm_queue'])

        # 计算波动
        max_high = max(state['high_queue'])
        min_low = min(state['low_queue'])
        volatility = max_high / (min_low + self.eps) - 1.0

        # 计算因子值
        result = mtm_mean * volatility

        return result

    def __str__(self) -> str:
        return f"MtmMeanV8({self.period})"
