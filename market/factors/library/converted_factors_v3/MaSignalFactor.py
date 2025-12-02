#!/usr/bin/env python3
"""
MaSignal因子 - 价格偏离均线的标准化

原始公式:
signal = close - close.rolling(n).mean()
MaSignal = (signal - signal.rolling(n).min()) / (signal.rolling(n).max() - signal.rolling(n).min() + eps)

特征:
- 计算价格与MA的偏离
- 对偏离值进行Min-Max标准化
- 衡量相对强弱
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MaSignalFactor(BaseFactor):
    """
    MaSignal因子 - 标准化的价格偏离度

    计算逻辑：
    1. 计算价格与MA的偏离：close - MA(close)
    2. 对偏离值进行Min-Max标准化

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
        """增量计算MaSignal因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'close_sum': 0.0,
                'signal_queue': deque(maxlen=self.period)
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

        # 计算MA和偏离
        ma = state['close_sum'] / self.period
        signal = close - ma
        state['signal_queue'].append(signal)

        # 需要足够的signal数据进行标准化
        if len(state['signal_queue']) < self.period:
            return None

        # Min-Max标准化
        signal_min = min(state['signal_queue'])
        signal_max = max(state['signal_queue'])

        if signal_max - signal_min < self.eps:
            result = 0.5  # 无波动时返回中间值
        else:
            result = (signal - signal_min) / (signal_max - signal_min + self.eps)

        return result

    def __str__(self) -> str:
        return f"MaSignal({self.period})"
