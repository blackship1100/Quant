#!/usr/bin/env python3
"""
PacLowerV2因子 - 下轨与收盘价差异归一化

原始公式:
lower = low.ewm(alpha=1/n, adjust=False).mean()
lower = lower - close
factor = scale_01(lower, n)  # 0-1归一化

特征:
- 低价EWM与收盘价的差异
- 衡量收盘价相对于下轨的位置
- 0-1归一化
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PacLowerV2Factor(BaseFactor):
    """
    PacLowerV2因子 - 下轨与收盘价差异归一化

    计算逻辑:
    1. 计算低价的EWM (alpha=1/n)
    2. 计算差异 = lower_ewm - close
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
        """增量计算PacLowerV2因子"""
        low = market_data.low
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'lower_ewm': None,
                'diff_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算lower的EWM
        if state['lower_ewm'] is None:
            state['lower_ewm'] = low
            return None
        else:
            state['lower_ewm'] = self.alpha * low + (1.0 - self.alpha) * state['lower_ewm']

        # 计算差异
        diff = state['lower_ewm'] - close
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
        return f"PacLowerV2({self.period})"
