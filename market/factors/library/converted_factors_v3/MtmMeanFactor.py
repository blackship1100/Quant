#!/usr/bin/env python3
"""
MtmMean因子 - 动量均值

原始公式:
MtmMean = (close / close.shift(n) - 1).rolling(n).mean()

特征:
- 计算n期收益率
- 对收益率求均值
- 简单的动量平滑指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmMeanFactor(BaseFactor):
    """
    MtmMean因子 - 平滑动量指标

    计算逻辑：
    1. 计算n期价格变化率
    2. 对变化率求均值

    参数：
    - period: 动量周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmMean因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'mtm_queue': deque(maxlen=self.period),
                'mtm_sum': 0.0
            }

        state = self._states[symbol]
        state['close_queue'].append(close)

        # 需要足够数据计算动量
        if len(state['close_queue']) < self.period + 1:
            return None

        # 计算动量
        old_close = state['close_queue'][0]
        mtm = (close - old_close) / (old_close + self.eps)

        # 更新动量队列和累计和
        if len(state['mtm_queue']) == self.period:
            state['mtm_sum'] -= state['mtm_queue'][0]

        state['mtm_queue'].append(mtm)
        state['mtm_sum'] += mtm

        # 需要足够的动量数据
        if len(state['mtm_queue']) < self.period:
            return None

        # 计算动量均值
        result = state['mtm_sum'] / self.period

        return result

    def __str__(self) -> str:
        return f"MtmMean({self.period})"
