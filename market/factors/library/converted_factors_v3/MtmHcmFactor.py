#!/usr/bin/env python3
"""
MtmHcm因子 - 高价动量减收盘价均线比率

原始公式:
mtm = high / high.shift(n) - 1
mtm_mean = mtm.rolling(n).mean()
ma = close.rolling(n).mean()
cm = close / ma
MtmHcm = (mtm_mean - cm) / cm

特征:
- 使用高价计算动量
- 比较动量均值与价格相对均线位置
- 衡量高价动量与价格位置的背离
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmHcmFactor(BaseFactor):
    """
    MtmHcm因子 - 高价动量与价格位置对比

    计算逻辑：
    1. 计算高价的n期动量并求均值
    2. 计算收盘价相对均线的位置cm
    3. (mtm_mean - cm) / cm

    参数：
    - period: 滚动周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmHcm因子"""
        close = market_data.close
        high = market_data.high

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period + 1),
                'close_queue': deque(maxlen=self.period),
                'close_sum': 0.0,
                'mtm_queue': deque(maxlen=self.period),
                'mtm_sum': 0.0
            }

        state = self._states[symbol]

        # 更新队列
        state['high_queue'].append(high)

        if len(state['close_queue']) == self.period:
            state['close_sum'] -= state['close_queue'][0]
        state['close_queue'].append(close)
        state['close_sum'] += close

        # 需要足够数据计算动量
        if len(state['high_queue']) < self.period + 1:
            return None

        # 计算高价动量
        old_high = state['high_queue'][0]
        mtm = (high - old_high) / (old_high + self.eps)

        # 更新动量队列
        if len(state['mtm_queue']) == self.period:
            state['mtm_sum'] -= state['mtm_queue'][0]
        state['mtm_queue'].append(mtm)
        state['mtm_sum'] += mtm

        # 需要足够的数据
        if len(state['mtm_queue']) < self.period:
            return None
        if len(state['close_queue']) < self.period:
            return None

        # 计算动量均值
        mtm_mean = state['mtm_sum'] / self.period

        # 计算MA和cm
        ma = state['close_sum'] / self.period
        cm = close / (ma + self.eps)

        # 计算因子值
        result = (mtm_mean - cm) / (cm + self.eps)

        return result

    def __str__(self) -> str:
        return f"MtmHcm({self.period})"
