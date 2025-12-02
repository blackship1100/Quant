#!/usr/bin/env python3
"""
Lcsd因子 - 低价相对均值偏离度

原始公式:
median = close.rolling(n).mean()
Lcsd = (low - median) / (low + eps)

特征:
- 衡量最低价相对于收盘价均值的偏离
- 归一化到相对比率形式
- 负值表示低价低于均线，可能超卖
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class LcsdFactor(BaseFactor):
    """
    Lcsd因子 - 低价相对均值偏离指标

    计算逻辑：
    1. 计算收盘价的滚动均值
    2. 计算 (low - mean_close) / low

    参数：
    - period: 滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Lcsd因子"""
        close = market_data.close
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'close_sum': 0.0
            }

        state = self._states[symbol]

        # 更新队列和累计和
        if len(state['close_queue']) == self.period:
            state['close_sum'] -= state['close_queue'][0]

        state['close_queue'].append(close)
        state['close_sum'] += close

        # 需要足够的数据
        if len(state['close_queue']) < self.period:
            return None

        # 计算均值
        median = state['close_sum'] / self.period

        # 计算因子值
        result = (low - median) / (low + self.eps)

        return result

    def __str__(self) -> str:
        return f"Lcsd({self.period})"
