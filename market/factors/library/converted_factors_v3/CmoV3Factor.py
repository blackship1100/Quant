#!/usr/bin/env python3
"""
CmoV3因子 - CMO的移动平均版本
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CmoV3Factor(BaseFactor):
    """
    CmoV3因子

    原理：
    - momentum = close - close_prev
    - up = MAX(momentum, 0)
    - dn = MAX(-momentum, 0)
    - up_sum = SUM(up, n)
    - dn_sum = SUM(dn, n)
    - cmo = (up_sum - dn_sum) / (up_sum + dn_sum) * 100
    - factor = MA(cmo, n)

    因子特征：
    - CMO的平滑版本
    - 使用移动平均减少噪音
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        CmoV3增量计算
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_price': None,
                'ups': deque(maxlen=self.period),
                'downs': deque(maxlen=self.period),
                'cmo_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 第一次调用，只记录价格
        if state['prev_price'] is None:
            state['prev_price'] = current_price
            return None

        # 计算momentum
        momentum = current_price - state['prev_price']
        up = max(momentum, 0)
        down = abs(min(momentum, 0))

        state['ups'].append(up)
        state['downs'].append(down)
        state['prev_price'] = current_price

        # 需要至少period个数据点计算CMO
        if len(state['ups']) < self.period:
            return None

        # 计算CMO
        up_sum = sum(state['ups'])
        dn_sum = sum(state['downs'])

        eps = 1e-9
        cmo = (up_sum - dn_sum) / (up_sum + dn_sum + eps) * 100

        state['cmo_values'].append(cmo)

        # 需要至少period个CMO值才能计算移动平均
        if len(state['cmo_values']) < self.period:
            return None

        # 计算CMO的移动平均
        result = np.mean(state['cmo_values'])

        return result

    def __str__(self) -> str:
        return f"CmoV3({self.period})"
