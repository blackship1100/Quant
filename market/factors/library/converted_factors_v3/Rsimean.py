#!/usr/bin/env python3
"""
Rsimean因子 - RSI的均值版本
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RsimeanFactor(BaseFactor):
    """
    Rsimean因子 - RSI的均值平滑版本

    原理:
    1. 先计算rsi_v2 (rolling sum版本)
    2. 再对rsi取moving average

    特点:
    - 双重平滑，更稳定
    - 减少噪音
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        算法:
        1. 计算RSI (rolling sum版本)
        2. 对RSI序列取moving average
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': current_price,
                'ups': deque(maxlen=self.period),
                'downs': deque(maxlen=self.period),
                'sum_up': 0.0,
                'sum_down': 0.0,
                'rsi_values': deque(maxlen=self.period),  # RSI序列
                'rsi_sum': 0.0,
            }
            return None

        state = self._states[symbol]

        # 计算价格变化
        diff = current_price - state['last_close']
        state['last_close'] = current_price

        # 分离上涨和下跌
        up = max(diff, 0.0)
        down = max(-diff, 0.0)

        # 更新RSI计算的滚动窗口
        if len(state['ups']) == self.period:
            state['sum_up'] -= state['ups'][0]
            state['sum_down'] -= state['downs'][0]

        state['ups'].append(up)
        state['downs'].append(down)
        state['sum_up'] += up
        state['sum_down'] += down

        # RSI计算
        if len(state['ups']) < self.period:
            return None

        denominator = state['sum_up'] + state['sum_down']
        if denominator == 0:
            rsi = 0.5
        else:
            rsi = state['sum_up'] / denominator

        # 对RSI取moving average
        if len(state['rsi_values']) == self.period:
            state['rsi_sum'] -= state['rsi_values'][0]

        state['rsi_values'].append(rsi)
        state['rsi_sum'] += rsi

        if len(state['rsi_values']) < self.period:
            return None

        rsimean = state['rsi_sum'] / self.period

        return float(rsimean)

    def reset(self):
        """重置状态"""
        self._states.clear()
