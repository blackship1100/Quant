#!/usr/bin/env python3
"""
Demaker因子 - 趋势强度指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DemakerFactor(BaseFactor):
    """
    Demaker因子

    原理：
    - Demax = MAX(high - high_prev, 0)
    - Demin = MAX(low_prev - low, 0)
    - Demax_ma = MA(Demax, n)
    - Demin_ma = MA(Demin, n)
    - factor = Demax_ma / (Demax_ma + Demin_ma)

    因子特征：
    - 衡量上升和下降趋势的相对强度
    - > 0.7 上升趋势强烈
    - < 0.3 下跌趋势强烈
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Demaker增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'demax_values': deque(maxlen=self.period),
                'demin_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 第一次调用，只记录价格
        if state['prev_high'] is None:
            state['prev_high'] = market_data.high
            state['prev_low'] = market_data.low
            return None

        # 计算Demax和Demin
        demax = max(market_data.high - state['prev_high'], 0)
        demin = max(state['prev_low'] - market_data.low, 0)

        state['demax_values'].append(demax)
        state['demin_values'].append(demin)
        state['prev_high'] = market_data.high
        state['prev_low'] = market_data.low

        # 需要至少period个数据点
        if len(state['demax_values']) < self.period:
            return None

        # 计算MA
        demax_ma = np.mean(state['demax_values'])
        demin_ma = np.mean(state['demin_values'])

        # 计算因子值
        denominator = demax_ma + demin_ma
        if denominator == 0:
            return None

        result = demax_ma / denominator

        return result

    def __str__(self) -> str:
        return f"Demaker({self.period})"
