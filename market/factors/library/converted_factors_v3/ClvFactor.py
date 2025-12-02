#!/usr/bin/env python3
"""
Clv因子 - 收盘价位置值（Close Location Value）
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ClvFactor(BaseFactor):
    """
    Clv因子

    原理：
    - CLV = (2*close - low - high) / (high - low)
    - factor = MA(CLV, n)

    因子特征：
    - 衡量收盘价在日内价格范围中的位置
    - 接近1表示收盘价接近最高价
    - 接近-1表示收盘价接近最低价
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Clv增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'clv_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算CLV
        high_low = market_data.high - market_data.low

        if high_low == 0:
            clv = 0
        else:
            clv = (2 * market_data.close - market_data.low - market_data.high) / high_low

        state['clv_values'].append(clv)

        # 需要至少1个数据点
        if len(state['clv_values']) < 1:
            return None

        # 计算因子值（移动平均）
        result = sum(state['clv_values']) / len(state['clv_values'])

        return result

    def __str__(self) -> str:
        return f"Clv({self.period})"
