#!/usr/bin/env python3
"""
PacUpperV2因子 - 收盘价与上轨差异归一化

原始公式:
upper = high.ewm(alpha=1/n, adjust=False).mean()
upper = close - upper
factor = scale_01(upper, n)  # 0-1归一化

特征:
- 收盘价与高价EWM的差异
- 衡量收盘价相对于上轨的位置
- 0-1归一化
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PacUpperV2Factor(BaseFactor):
    """
    PacUpperV2因子 - 收盘价与上轨差异归一化

    计算逻辑:
    1. 计算高价的EWM (alpha=1/n)
    2. 计算差异 = close - upper_ewm
    3. 对差异进行0-1归一化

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
        """增量计算PacUpperV2因子"""
        high = market_data.high
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'upper_ewm': None,
                'diff_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算upper的EWM
        if state['upper_ewm'] is None:
            state['upper_ewm'] = high
            return None
        else:
            state['upper_ewm'] = self.alpha * high + (1.0 - self.alpha) * state['upper_ewm']

        # 计算差异
        diff = close - state['upper_ewm']
        state['diff_queue'].append(diff)

        # 需要足够的数据
        if len(state['diff_queue']) < self.period:
            return None

        # 计算0-1归一化
        min_val = min(state['diff_queue'])
        max_val = max(state['diff_queue'])

        if abs(max_val - min_val) < self.eps:
            result = 0.5
        else:
            result = (diff - min_val) / (max_val - min_val + self.eps)

        return result

    def __str__(self) -> str:
        return f"PacUpperV2({self.period})"
