#!/usr/bin/env python3
"""
PacLower因子 - 下轨EWM归一化

原始公式:
lower = low.ewm(alpha=1/n, adjust=False).mean()
factor = scale_01(lower, n)  # 0-1归一化

特征:
- 低价的EWM平滑
- 0-1归一化到窗口范围
- 衡量下轨的相对位置
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PacLowerFactor(BaseFactor):
    """
    PacLower因子 - 下轨EWM归一化

    计算逻辑:
    1. 计算低价的EWM (alpha=1/n)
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
        """增量计算PacLower因子"""
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'lower_ewm': None,
                'lower_ewm_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算lower的EWM
        if state['lower_ewm'] is None:
            state['lower_ewm'] = low
        else:
            state['lower_ewm'] = self.alpha * low + (1.0 - self.alpha) * state['lower_ewm']

        # 添加到队列
        state['lower_ewm_queue'].append(state['lower_ewm'])

        # 需要足够的数据
        if len(state['lower_ewm_queue']) < self.period:
            return None

        # 计算0-1归一化
        min_val = min(state['lower_ewm_queue'])
        max_val = max(state['lower_ewm_queue'])

        if abs(max_val - min_val) < self.eps:
            result = 0.5
        else:
            result = (state['lower_ewm'] - min_val) / (max_val - min_val + self.eps)

        return result

    def __str__(self) -> str:
        return f"PacLower({self.period})"
