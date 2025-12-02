#!/usr/bin/env python3
"""
Cr因子 - 能量指标（Cr）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CrFactor(BaseFactor):
    """
    Cr因子

    原理：
    - typ = (high + low + close) / 3
    - h = MAX(high - typ_prev, 0)
    - l = MAX(typ_prev - low, 0)
    - factor = 100 * SUM(h, n) / (SUM(l, n) + eps)

    因子特征：
    - 能量指标，衡量价格突破能量
    - 值越大表示向上能量越强
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Cr增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_typ': None,
                'h_values': deque(maxlen=self.period),
                'l_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算当前typ
        typ = (market_data.high + market_data.low + market_data.close) / 3

        # 第一次调用，只记录typ
        if state['prev_typ'] is None:
            state['prev_typ'] = typ
            return None

        # 计算h和l
        h = max(market_data.high - state['prev_typ'], 0)
        l = max(state['prev_typ'] - market_data.low, 0)

        state['h_values'].append(h)
        state['l_values'].append(l)
        state['prev_typ'] = typ

        # 需要至少period个数据点
        if len(state['h_values']) < self.period:
            return None

        # 计算因子值
        h_sum = sum(state['h_values'])
        l_sum = sum(state['l_values'])

        eps = 1e-9
        result = 100 * h_sum / (l_sum + eps)

        return result

    def __str__(self) -> str:
        return f"Cr({self.period})"
