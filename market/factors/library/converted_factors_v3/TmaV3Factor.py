#!/usr/bin/env python3
"""
Tma_v3因子 - 基于高低点的三角移动平均偏离
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TmaV3Factor(BaseFactor):
    """
    Tma_v3因子 - 基于高低点的三角移动平均偏离

    原理：
    - 使用(MAX(high, n) + MIN(low, n)) / 2作为基础
    - ts = (MAX(high, n) + MIN(low, n)) / 2
    - close_ma = MA(ts, n)
    - TMA = MA(close_ma, n)
    - 因子 = close / TMA - 1

    因子特征：
    - 基于高低点范围的中点
    - 更关注价格通道
    - 区别于Tma_v2使用单期HL
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Tma_v3增量计算

        使用rolling max(high)和min(low)
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_window': deque(maxlen=self.period),
                'low_window': deque(maxlen=self.period),
                'ts_window': deque(maxlen=self.period),
                'ma1_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 添加high/low
        state['high_window'].append(current_high)
        state['low_window'].append(current_low)

        # 需要足够数据
        if len(state['high_window']) < self.period:
            return None

        # 计算max(high)和min(low)
        max_high = np.max(state['high_window'])
        min_low = np.min(state['low_window'])

        # 计算ts
        ts = (max_high + min_low) / 2

        # 添加ts
        state['ts_window'].append(ts)

        # 需要足够数据计算MA1
        if len(state['ts_window']) < self.period:
            return None

        # 计算MA1
        ma1 = np.mean(state['ts_window'])

        # 添加MA1
        state['ma1_window'].append(ma1)

        # 需要足够数据计算TMA
        if len(state['ma1_window']) < self.period:
            return None

        # 计算TMA
        tma = np.mean(state['ma1_window'])

        # 计算因子
        if tma == 0:
            result = 0.0
        else:
            result = current_close / tma - 1

        return result
