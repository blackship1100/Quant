#!/usr/bin/env python3
"""
Kpower因子 - K线多空力量

原始公式:
k_power = (close - open)/avg_price * 0.6
          + 0.2 * (min(close, open) - low)/avg_price
          - 0.2 * (high - max(close, open))/avg_price
Kpower = k_power.rolling(n).sum()

特征:
- 实体力量占0.6权重
- 下影线力量占0.2权重（多方）
- 上影线力量占-0.2权重（空方）
- 滚动求和累积力量
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KpowerFactor(BaseFactor):
    """
    Kpower因子 - K线多空力量指标

    计算逻辑：
    1. 计算单根K线的多空力量 (实体0.6 + 下影0.2 - 上影0.2)
    2. 滚动求和n期的力量

    参数：
    - period: 滚动求和周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Kpower因子"""
        close = market_data.close
        open_price = market_data.open
        high = market_data.high
        low = market_data.low
        avg_price = market_data.avg_price

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'kpower_queue': deque(maxlen=self.period),
                'kpower_sum': 0.0
            }

        state = self._states[symbol]

        # 计算单根K线的力量
        # 实体力量
        body_power = (close - open_price) / (avg_price + self.eps) * 0.6

        # 下影线力量（多方）
        min_co = min(close, open_price)
        lower_shadow = 0.2 * (min_co - low) / (avg_price + self.eps)

        # 上影线力量（空方）
        max_co = max(close, open_price)
        upper_shadow = 0.2 * (high - max_co) / (avg_price + self.eps)

        # 综合力量
        k_power = body_power + lower_shadow - upper_shadow

        # 更新队列和累计和
        if len(state['kpower_queue']) == self.period:
            state['kpower_sum'] -= state['kpower_queue'][0]

        state['kpower_queue'].append(k_power)
        state['kpower_sum'] += k_power

        # 需要足够的数据
        if len(state['kpower_queue']) < self.period:
            return None

        return state['kpower_sum']

    def __str__(self) -> str:
        return f"Kpower({self.period})"
