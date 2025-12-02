#!/usr/bin/env python3
"""
MakV2因子 - 均线动量的均值

原始公式:
ma = close.rolling(n).mean()
Mak = (ma / ma.shift(1) - 1) * 1000
MakV2 = Mak.rolling(n).mean()

特征:
- 计算均线的变化率
- 乘以1000放大
- 再对变化率求均值
- 双重平滑的动量指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MakV2Factor(BaseFactor):
    """
    MakV2因子 - 均线动量平滑指标

    计算逻辑：
    1. 计算收盘价的MA
    2. 计算MA的变化率并乘以1000
    3. 对变化率求均值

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
        """增量计算MakV2因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'close_sum': 0.0,
                'ma_last': None,
                'mak_queue': deque(maxlen=self.period),
                'mak_sum': 0.0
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

        # 计算Mak (需要上一个MA值)
        if state['ma_last'] is None:
            state['ma_last'] = ma
            return None

        mak = (ma / (state['ma_last'] + self.eps) - 1.0) * 1000.0
        state['ma_last'] = ma

        # 更新Mak队列和累计和
        if len(state['mak_queue']) == self.period:
            state['mak_sum'] -= state['mak_queue'][0]

        state['mak_queue'].append(mak)
        state['mak_sum'] += mak

        # 需要足够的Mak数据
        if len(state['mak_queue']) < self.period:
            return None

        # 计算Mak的均值
        result = state['mak_sum'] / self.period

        return result

    def __str__(self) -> str:
        return f"MakV2({self.period})"
