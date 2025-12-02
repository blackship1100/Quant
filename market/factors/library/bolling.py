#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bolling因子 - 布林带 (完全增量计算版本)

布林带通过标准差构建价格通道，用于判断超买超卖和突破
"""

from typing import Optional, Dict, Any, Tuple
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class BollingFactor(BaseFactor):
    """
    Bolling因子 - 波动率通道类因子

    原理:
    - Middle = SMA(Close, period)
    - Upper = Middle + n_std * StdDev
    - Lower = Middle - n_std * StdDev
    - 因子值 = (Close - Middle) / (Upper - Lower)

    因子特征:
    - 因子值 > 0.5: 接近上轨，可能超买
    - 因子值 < -0.5: 接近下轨，可能超卖
    - 突破上轨: 强势上涨
    - 突破下轨: 强势下跌
    - 带宽收窄: 波动率降低，可能突破
    - 带宽扩大: 波动率升高，趋势明显
    """

    def __init__(self, name: str, period: int = 20, n_std: float = 2.0, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.n_std = n_std
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Bolling增量计算"""
        current_price = market_data.close

        # 初始化
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=self.period),
                'sum': 0.0,
                'sum_sq': 0.0
            }

        state = self._states[symbol]
        prices = state['prices']

        # 更新队列
        if len(prices) == self.period:
            old_price = prices[0]
            state['sum'] -= old_price
            state['sum_sq'] -= old_price ** 2

        prices.append(current_price)
        state['sum'] += current_price
        state['sum_sq'] += current_price ** 2

        # 数据不足
        if len(prices) < self.period:
            return None

        # 计算MA
        ma = state['sum'] / self.period

        # 计算标准差
        variance = (state['sum_sq'] / self.period) - (ma ** 2)
        std = variance ** 0.5 if variance > 0 else 0

        # 计算上下轨
        upper = ma + self.n_std * std
        lower = ma - self.n_std * std

        # 计算因子值（归一化位置）
        if upper == lower:
            return 0.0

        factor_value = (current_price - ma) / (upper - lower)

        return factor_value

    def get_bands(self, symbol: str) -> Optional[Dict]:
        """获取布林带数值"""
        if symbol not in self._states:
            return None

        state = self._states[symbol]
        if len(state['prices']) < self.period:
            return None

        ma = state['sum'] / self.period
        variance = (state['sum_sq'] / self.period) - (ma ** 2)
        std = variance ** 0.5 if variance > 0 else 0

        return {
            'middle': ma,
            'upper': ma + self.n_std * std,
            'lower': ma - self.n_std * std,
            'bandwidth': 2 * self.n_std * std
        }

    def __str__(self) -> str:
        return f"Bolling({self.period},{self.n_std})"
