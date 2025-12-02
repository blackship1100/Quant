#!/usr/bin/env python3
"""
Tma_v2因子 - 基于HL中点的三角移动平均偏离
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TmaV2Factor(BaseFactor):
    """
    Tma_v2因子 - 基于HL中点的三角移动平均偏离

    原理：
    - 使用(high+low)/2作为典型价格
    - ts = (high + low) / 2
    - close_ma = MA(ts, n)
    - TMA = MA(close_ma, n)
    - 因子 = close / TMA - 1

    因子特征：
    - 基于价格中点的TMA
    - 更关注价格区间中心
    - 区别于Tma使用close
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Tma_v2增量计算

        使用(high+low)/2替代close
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'ts_window': deque(maxlen=self.period),
                'ma1_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算典型价格
        ts = (current_high + current_low) / 2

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
        result = current_close / (tma + eps) - 1

        return result
