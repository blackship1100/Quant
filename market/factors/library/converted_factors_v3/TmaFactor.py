#!/usr/bin/env python3
"""
Tma因子 - 三角移动平均偏离
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TmaFactor(BaseFactor):
    """
    Tma因子 - 三角移动平均偏离（Triangular Moving Average）

    原理：
    - 双重移动平均，赋予中间时间更高权重
    - MA1 = MA(close, n)
    - TMA = MA(MA1, n)
    - 因子 = close / TMA - 1

    因子特征：
    - 比普通MA更平滑
    - 正值表示价格高于TMA
    - 负值表示价格低于TMA
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Tma增量计算

        维护两层MA窗口
        """
        current_close = market_data.close
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period),
                'ma1_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 添加close
        state['close_window'].append(current_close)

        # 需要足够数据计算MA1
        if len(state['close_window']) < self.period:
            return None

        # 计算MA1
        ma1 = np.mean(state['close_window'])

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
