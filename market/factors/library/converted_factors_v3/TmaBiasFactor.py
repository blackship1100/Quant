#!/usr/bin/env python3
"""
TmaBias因子 - 三角移动平均偏离（与Tma相同）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TmaBiasFactor(BaseFactor):
    """
    TmaBias因子 - 三角移动平均偏离

    原理：
    - 与Tma完全相同
    - close_ma = MA(close, n)
    - TMA = MA(close_ma, n)
    - 因子 = close / TMA - 1

    因子特征：
    - 衡量价格偏离TMA的程度
    - 正值看涨，负值看跌
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        TmaBias增量计算

        与Tma相同的实现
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
