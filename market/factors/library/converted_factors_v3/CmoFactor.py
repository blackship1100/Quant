#!/usr/bin/env python3
"""
Cmo因子 - Chande Momentum Oscillator
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CmoFactor(BaseFactor):
    """
    Cmo因子

    原理：
    - SU = SUM(MAX(close - close_prev, 0), n)
    - SD = SUM(MAX(close_prev - close, 0), n)
    - CMO = (SU - SD) / (SU + SD) * 100

    因子特征：
    - 动量振荡器
    - 范围：-100 到 +100
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Cmo增量计算
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_price': None,
                'ups': deque(maxlen=self.period),
                'downs': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 第一次调用，只记录价格
        if state['prev_price'] is None:
            state['prev_price'] = current_price
            return None

        # 计算涨跌
        change = current_price - state['prev_price']
        up = max(change, 0)
        down = max(-change, 0)

        state['ups'].append(up)
        state['downs'].append(down)
        state['prev_price'] = current_price

        # 需要至少period个数据点
        if len(state['ups']) < self.period:
            return None

        # 计算SU和SD
        su = sum(state['ups'])
        sd = sum(state['downs'])

        # 计算CMO
        eps = 1e-9
        result = (su - sd) / (su + sd + eps) * 100

        return result

    def __str__(self) -> str:
        return f"Cmo({self.period})"
