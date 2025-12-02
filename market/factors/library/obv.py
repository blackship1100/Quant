#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OBV因子 - 能量潮指标 (完全增量计算版本)

OBV通过累积成交量判断资金流向，用于确认趋势和发现背离
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class OBVFactor(BaseFactor):
    """
    OBV因子 - 成交量类因子

    原理:
    - 价格上涨: OBV += Volume
    - 价格下跌: OBV -= Volume
    - 价格不变: OBV 不变
    - 因子值 = OBV变化率 = (OBV - OBV_MA) / OBV_MA

    因子特征:
    - OBV上升 + 价格上涨: 趋势强劲
    - OBV下降 + 价格下跌: 趋势强劲
    - OBV上升 + 价格下跌: 可能反转向上（底背离）
    - OBV下降 + 价格上涨: 可能反转向下（顶背离）
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """OBV增量计算"""
        current_price = market_data.close
        volume = market_data.volume

        # 初始化
        if symbol not in self._states:
            self._states[symbol] = {
                'obv': 0.0,
                'prev_price': current_price,
                'obv_queue': deque(maxlen=self.period),
                'obv_sum': 0.0
            }
            return None

        state = self._states[symbol]
        prev_price = state['prev_price']

        # 更新OBV
        if current_price > prev_price:
            state['obv'] += volume
        elif current_price < prev_price:
            state['obv'] -= volume
        # 价格不变，OBV不变

        state['prev_price'] = current_price

        # 维护OBV队列计算MA
        obv_queue = state['obv_queue']
        if len(obv_queue) == self.period:
            state['obv_sum'] -= obv_queue[0]

        obv_queue.append(state['obv'])
        state['obv_sum'] += state['obv']

        # 数据不足
        if len(obv_queue) < self.period:
            return None

        # 计算OBV_MA
        obv_ma = state['obv_sum'] / self.period

        # 计算因子值（OBV相对MA的变化率）
        if abs(obv_ma) < 1e-10:
            return 0.0

        factor_value = (state['obv'] - obv_ma) / abs(obv_ma)

        return factor_value

    def get_obv(self, symbol: str) -> Optional[float]:
        """获取当前OBV值"""
        if symbol not in self._states:
            return None
        return self._states[symbol]['obv']

    def __str__(self) -> str:
        return f"OBV({self.period})"
