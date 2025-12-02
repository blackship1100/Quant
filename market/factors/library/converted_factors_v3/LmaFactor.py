#!/usr/bin/env python3
"""
Lma因子 - 低价相对均线偏离率

原始公式:
low_ma = low.rolling(n).mean()
Lma = low / low_ma - 1

特征:
- LMA是低价的移动平均线
- 衡量当前低价相对于低价均线的偏离程度
- 正值表示高于均线，负值表示低于均线
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class LmaFactor(BaseFactor):
    """
    Lma因子 - 低价均线偏离率

    计算逻辑：
    1. 计算低价的滚动均值
    2. 计算 low / low_ma - 1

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
        """增量计算Lma因子"""
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'low_queue': deque(maxlen=self.period),
                'low_sum': 0.0
            }

        state = self._states[symbol]

        # 更新队列和累计和
        if len(state['low_queue']) == self.period:
            state['low_sum'] -= state['low_queue'][0]

        state['low_queue'].append(low)
        state['low_sum'] += low

        # 需要足够的数据
        if len(state['low_queue']) < self.period:
            return None

        # 计算低价均线
        low_ma = state['low_sum'] / self.period

        # 计算因子值
        result = low / (low_ma + self.eps) - 1.0

        return result

    def __str__(self) -> str:
        return f"Lma({self.period})"
