#!/usr/bin/env python3
"""
PacUpper因子 - 上轨EWM归一化

原始公式:
upper = high.ewm(alpha=1/n, adjust=False).mean()
factor = scale_01(upper, n)  # 0-1归一化

特征:
- 高价的EWM平滑
- 0-1归一化到窗口范围
- 衡量上轨的相对位置
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PacUpperFactor(BaseFactor):
    """
    PacUpper因子 - 上轨EWM归一化

    计算逻辑:
    1. 计算高价的EWM (alpha=1/n)
    2. 对EWM结果进行0-1归一化
    3. normalized = (value - min) / (max - min)

    参数:
    - period: 滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 1.0 / period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算PacUpper因子"""
        high = market_data.high

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'upper_ewm': None,
                'upper_ewm_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算upper的EWM
        if state['upper_ewm'] is None:
            state['upper_ewm'] = high
        else:
            state['upper_ewm'] = self.alpha * high + (1.0 - self.alpha) * state['upper_ewm']

        # 添加到队列
        state['upper_ewm_queue'].append(state['upper_ewm'])

        # 需要足够的数据
        if len(state['upper_ewm_queue']) < self.period:
            return None

        # 计算0-1归一化
        min_val = min(state['upper_ewm_queue'])
        max_val = max(state['upper_ewm_queue'])

        if abs(max_val - min_val) < self.eps:
            result = 0.5
        else:
            result = (state['upper_ewm'] - min_val) / (max_val - min_val + self.eps)

        return result

    def __str__(self) -> str:
        return f"PacUpper({self.period})"
