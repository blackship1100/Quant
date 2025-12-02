#!/usr/bin/env python3
"""
Turtle因子 - 海龟通道突破
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TurtleFactor(BaseFactor):
    """
    Turtle因子 - 海龟通道突破指标

    原理：
    - 计算开盘/收盘价的上下轨
    - up = MAX(max(open, close), n).shift(1)
    - dn = MIN(min(open, close), n).shift(1)
    - d = 0 if dn <= close <= up
    - d = close - up if close > up
    - d = close - dn if close < dn
    - 因子 = d / (up - dn)

    因子特征：
    - 衡量突破通道的程度
    - 正值表示向上突破
    - 负值表示向下突破
    - 0表示在通道内
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Turtle增量计算

        维护open_close_high/low窗口，计算通道
        """
        current_close = market_data.close
        current_open = market_data.open
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'open_close_high_window': deque(maxlen=self.period),
                'open_close_low_window': deque(maxlen=self.period),
                'last_up': None,
                'last_dn': None
            }

        state = self._states[symbol]

        # 计算open_close_high/low
        open_close_high = max(current_open, current_close)
        open_close_low = min(current_open, current_close)

        # 添加到窗口
        state['open_close_high_window'].append(open_close_high)
        state['open_close_low_window'].append(open_close_low)

        # 需要足够数据
        if len(state['open_close_high_window']) < self.period:
            return None

        # 计算up和dn
        up = np.max(state['open_close_high_window'])
        dn = np.min(state['open_close_low_window'])

        # 使用shift(1)，即使用上一期的up/dn
        if state['last_up'] is None:
            state['last_up'] = up
            state['last_dn'] = dn
            return None

        # 计算d
        if state['last_dn'] <= current_close <= state['last_up']:
            d = 0.0
        elif current_close > state['last_up']:
            d = current_close - state['last_up']
        else:  # current_close < state['last_dn']
            d = current_close - state['last_dn']

        # 计算因子
        channel_width = state['last_up'] - state['last_dn']
        if channel_width < eps:
            result = 0.0
        else:
            result = d / (channel_width + eps)

        # 更新状态
        state['last_up'] = up
        state['last_dn'] = dn

        return result
