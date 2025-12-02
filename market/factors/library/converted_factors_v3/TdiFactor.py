#!/usr/bin/env python3
"""
Tdi因子 - 基于RSI的趋势方向指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TdiFactor(BaseFactor):
    """
    Tdi因子 - 基于RSI的趋势方向指标（Traders Dynamic Index）

    原理：
    - 先计算RSI
    - RSI_PriceLine = EMA(RSI, n)
    - RSI_SignalLine = EMA(RSI, 2*n)
    - TDI = RSI_PriceLine - RSI_SignalLine
    - 最后进行0-1归一化

    因子特征：
    - 衡量RSI的趋势方向
    - 正值表示短期RSI强于长期
    - 归一化后更稳定
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha_price = 2.0 / (period + 1)
        self.alpha_signal = 2.0 / (2 * period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Tdi增量计算

        计算RSI，双重EMA，然后0-1归一化
        """
        current_price = market_data.close
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_price': current_price,
                'up_sum': 0.0,
                'dn_sum': 0.0,
                'rsi_price_line': 50.0,
                'rsi_signal_line': 50.0,
                'signal_window': deque(maxlen=self.period),
                'count': 0
            }
            return None

        state = self._states[symbol]

        # 计算价格变化
        rtn = current_price - state['last_price']
        up = max(0, rtn)
        dn = abs(min(0, rtn))

        # 累积up/dn（前n个）
        if state['count'] < self.period:
            state['up_sum'] += up
            state['dn_sum'] += dn
            state['count'] += 1
            state['last_price'] = current_price
            return None

        # 计算RSI
        # 放大1000倍
        a = state['up_sum'] * 1000
        b = state['dn_sum'] * 1000
        rsi = a / (eps + a + b)

        # 计算EMA
        state['rsi_price_line'] = self.alpha_price * rsi + (1 - self.alpha_price) * state['rsi_price_line']
        state['rsi_signal_line'] = self.alpha_signal * rsi + (1 - self.alpha_signal) * state['rsi_signal_line']

        # 计算signal
        signal = state['rsi_price_line'] - state['rsi_signal_line']

        # 添加到窗口用于归一化
        state['signal_window'].append(signal)

        # 更新rolling sum（简单移动窗口）
        state['up_sum'] = state['up_sum'] - state['up_sum'] / self.period + up
        state['dn_sum'] = state['dn_sum'] - state['dn_sum'] / self.period + dn
        state['last_price'] = current_price

        # 需要足够数据归一化
        if len(state['signal_window']) < self.period:
            return None

        # 0-1归一化
        signal_array = np.array(state['signal_window'])
        signal_min = np.min(signal_array)
        signal_max = np.max(signal_array)

        if signal_max - signal_min < eps:
            result = 0.5
        else:
            result = (signal - signal_min) / (eps + signal_max - signal_min)

        return result
