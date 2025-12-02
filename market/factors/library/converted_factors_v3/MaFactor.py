#!/usr/bin/env python3
"""
Ma因子 - 收盘价均线的Min-Max标准化

原始公式:
signal = close.rolling(n).mean()
Ma = (signal - signal.rolling(n).min()) / (signal.rolling(n).max() - signal.rolling(n).min() + eps)

特征:
- 先计算收盘价的MA
- 再对MA进行Min-Max标准化到[0,1]
- 双重平滑
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MaFactor(BaseFactor):
    """
    Ma因子 - 标准化的移动平均线

    计算逻辑：
    1. 计算收盘价的滚动均值
    2. 对均值进行Min-Max标准化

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
        """增量计算Ma因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'close_sum': 0.0,
                'ma_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新收盘价队列和累计和
        if len(state['close_queue']) == self.period:
            state['close_sum'] -= state['close_queue'][0]

        state['close_queue'].append(close)
        state['close_sum'] += close

        # 需要足够的数据计算MA
        if len(state['close_queue']) < self.period:
            return None

        # 计算MA
        ma = state['close_sum'] / self.period
        state['ma_queue'].append(ma)

        # 需要足够的MA数据进行标准化
        if len(state['ma_queue']) < self.period:
            return None

        # Min-Max标准化
        ma_min = min(state['ma_queue'])
        ma_max = max(state['ma_queue'])

        if ma_max - ma_min < self.eps:
            result = 0.5  # 无波动时返回中间值
        else:
            result = (ma - ma_min) / (ma_max - ma_min + self.eps)

        return result

    def __str__(self) -> str:
        return f"Ma({self.period})"
