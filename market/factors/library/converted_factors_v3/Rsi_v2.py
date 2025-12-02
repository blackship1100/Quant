#!/usr/bin/env python3
"""
Rsi_v2因子 - RSI类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Rsi_v2Factor(BaseFactor):
    """
    Rsi_v2因子 - 动量类因子

    原理:
    close_dif = close - ref(close, 1)
    up = if(close_dif > 0, close_dif, 0)
    down = if(close_dif < 0, abs(close_dif), 0)
    a = sum(up, n)
    b = sum(down, n)
    rsi_v2 = a / (a + b)

    与标准RSI的区别:
    - 标准RSI使用EMA(指数移动平均)
    - Rsi_v2使用SUM(简单求和)
    - Rsi_v2对近期变化更敏感
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算 - 使用deque实现滚动窗口

        算法:
        1. 计算价格变化 diff = close - last_close
        2. 分离上涨和下跌
        3. 使用滚动窗口计算sum
        4. rsi = sum_up / (sum_up + sum_down)
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': current_price,
                'ups': deque(maxlen=self.period),      # 上涨序列
                'downs': deque(maxlen=self.period),    # 下跌序列
                'sum_up': 0.0,                         # 上涨总和
                'sum_down': 0.0,                       # 下跌总和
            }
            return None

        state = self._states[symbol]

        # 计算价格变化
        diff = current_price - state['last_close']
        state['last_close'] = current_price

        # 分离上涨和下跌
        up = max(diff, 0.0)
        down = max(-diff, 0.0)

        # 更新滚动窗口和总和
        if len(state['ups']) == self.period:
            # 窗口已满，移除最老的值
            state['sum_up'] -= state['ups'][0]
            state['sum_down'] -= state['downs'][0]

        state['ups'].append(up)
        state['downs'].append(down)
        state['sum_up'] += up
        state['sum_down'] += down

        # 需要至少period个数据点才输出
        if len(state['ups']) < self.period:
            return None

        # 计算RSI
        denominator = state['sum_up'] + state['sum_down']
        if denominator == 0:
            return 0.5  # 没有变化时返回中性值

        rsi = state['sum_up'] / denominator

        return float(rsi)

    def reset(self):
        """重置状态"""
        self._states.clear()
