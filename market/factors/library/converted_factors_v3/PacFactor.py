#!/usr/bin/env python3
"""
Pac因子 - 价格通道宽度变化

原始公式:
upper = high.ewm(span=n).mean()
lower = low.ewm(span=n).mean()
width = upper - lower
width_ma = width.rolling(n).mean()
factor = width / width_ma - 1

特征:
- 基于高低价EWM构造价格通道
- 通道宽度相对于均值的变化
- 衡量价格波动的变化
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PacFactor(BaseFactor):
    """
    Pac因子 - 价格通道宽度变化

    计算逻辑:
    1. 计算高价EWM和低价EWM
    2. 计算通道宽度 width = upper - lower
    3. 计算width的n期均值
    4. factor = width / width_ma - 1

    参数:
    - period: 滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Pac因子"""
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'upper_ewm': None,
                'lower_ewm': None,
                'width_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算upper和lower的EWM
        if state['upper_ewm'] is None:
            state['upper_ewm'] = high
            state['lower_ewm'] = low
            return None
        else:
            state['upper_ewm'] = self.alpha * high + (1.0 - self.alpha) * state['upper_ewm']
            state['lower_ewm'] = self.alpha * low + (1.0 - self.alpha) * state['lower_ewm']

        # 计算通道宽度
        width = state['upper_ewm'] - state['lower_ewm']
        state['width_queue'].append(width)

        # 需要足够的数据
        if len(state['width_queue']) < self.period:
            return None

        # 计算width均值
        width_ma = sum(state['width_queue']) / len(state['width_queue'])

        # 计算因子值
        result = width / (width_ma + self.eps) - 1.0

        return result

    def __str__(self) -> str:
        return f"Pac({self.period})"
