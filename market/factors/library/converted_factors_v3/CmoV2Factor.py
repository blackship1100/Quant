#!/usr/bin/env python3
"""
CmoV2因子 - CMO变体（使用最大值而非求和）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CmoV2Factor(BaseFactor):
    """
    CmoV2因子

    原理：
    - momentum = close - close_prev
    - up = MAX(momentum, 0)
    - dn = MAX(-momentum, 0)
    - up_max = ROLLING_MAX(up, n)
    - dn_max = ROLLING_MAX(dn, n)
    - factor = (up_max - dn_max) / (up_max + dn_max)

    因子特征：
    - CMO的变体，使用滚动最大值而非求和
    - 强调极端动量
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        CmoV2增量计算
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

        # 计算momentum
        momentum = current_price - state['prev_price']
        up = max(momentum, 0)
        down = abs(min(momentum, 0))

        state['ups'].append(up)
        state['downs'].append(down)
        state['prev_price'] = current_price

        # 需要至少period个数据点
        if len(state['ups']) < self.period:
            return None

        # 计算滚动最大值
        up_max = max(state['ups'])
        dn_max = max(state['downs'])

        # 计算因子值
        eps = 1e-9
        result = (up_max - dn_max) / (up_max + dn_max + eps)

        return result

    def __str__(self) -> str:
        return f"CmoV2({self.period})"
