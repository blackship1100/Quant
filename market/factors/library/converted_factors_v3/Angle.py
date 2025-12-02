#!/usr/bin/env python3
"""
Angle因子 - 线性回归角度
"""

from typing import Optional, Dict, Any
from collections import deque
import math
from market.factors.base import BaseFactor
from events import KlineEvent


class AngleFactor(BaseFactor):
    """
    Angle因子 - 线性回归角度指标

    原始公式:
    Angle = LINEARREG_ANGLE(close, timeperiod=n)

    计算收盘价的线性回归线角度（以度为单位）

    实现说明:
    - 使用滚动窗口计算线性回归斜率
    - 将斜率转换为角度（arctan）
    - 返回以度为单位的角度值
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Angle因子"""
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['closes'].append(close)

        if len(state['closes']) < self.period:
            return None

        # 计算线性回归斜率
        n = len(state['closes'])
        closes_list = list(state['closes'])
        
        # x = 0, 1, 2, ..., n-1
        sum_x = n * (n - 1) / 2
        sum_xx = n * (n - 1) * (2 * n - 1) / 6
        sum_y = sum(closes_list)
        sum_xy = sum(i * y for i, y in enumerate(closes_list))
        
        # 计算斜率: slope = (n*sum_xy - sum_x*sum_y) / (n*sum_xx - sum_x^2)
        denominator = n * sum_xx - sum_x * sum_x
        if abs(denominator) < 1e-10:
            return 0.0
            
        slope = (n * sum_xy - sum_x * sum_y) / denominator
        
        # 转换为角度（度）
        angle = math.atan(slope) * 180 / math.pi
        
        return float(angle)

    def reset(self):
        """重置状态"""
        self._states.clear()
