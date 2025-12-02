#!/usr/bin/env python3
"""
Pfe因子 - 价格效率指标 (Polarized Fractal Efficiency)

原始公式:
totle_y = close - close.shift(n-1)
direct_distance = sqrt(totle_y^2 + (n-1)^2)
each_y = close.diff()
each_distance = sqrt(each_y^2 + 1)
actual_distance = each_distance.rolling(n-1).sum()
PFE = 100 * (direct_distance / actual_distance)
pct_change = (close - close.shift(n-1)) / close.shift(n-1)
factor = PFE * pct_change

特征:
- 衡量价格路径的效率
- 直线距离与实际路径的比率
- 乘以收益率方向
"""

from collections import deque
from typing import Optional, Dict, Any
import math
from market.factors.base import BaseFactor
from events import KlineEvent


class PfeFactor(BaseFactor):
    """
    Pfe因子 - 价格效率指标

    计算逻辑:
    1. 计算首尾价格的直线距离
    2. 计算相邻价格间距离的累计和
    3. PFE = 100 * (直线距离 / 累计距离)
    4. factor = PFE * 收益率

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Pfe因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'prev_close': None,
                'distance_queue': deque(maxlen=self.period - 1)
            }

        state = self._states[symbol]

        # 计算相邻价格间距离
        if state['prev_close'] is not None:
            each_y = close - state['prev_close']
            each_distance = math.sqrt(each_y ** 2 + 1.0)
            state['distance_queue'].append(each_distance)

        # 更新状态
        state['prev_close'] = close
        state['close_queue'].append(close)

        # 需要足够的数据
        if len(state['close_queue']) < self.period or len(state['distance_queue']) < self.period - 1:
            return None

        # 计算首尾价格差
        close_start = state['close_queue'][0]
        totle_y = close - close_start

        # 计算直线距离
        direct_distance = math.sqrt(totle_y ** 2 + (self.period - 1) ** 2)

        # 计算实际路径距离
        actual_distance = sum(state['distance_queue'])

        # 计算PFE
        if actual_distance < self.eps:
            pfe = 0.0
        else:
            pfe = 100.0 * (direct_distance / actual_distance)

        # 计算收益率
        pct_change = totle_y / (close_start + self.eps)

        # 计算因子值
        result = pfe * pct_change

        return result

    def __str__(self) -> str:
        return f"Pfe({self.period})"
