#!/usr/bin/env python3
"""
HullmaSignal因子 - Hull Moving Average信号
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class HullmaSignalFactor(BaseFactor):
    """
    HullmaSignal因子 - Hull Moving Average信号

    原理：
    - X = 2*EMA(CLOSE, N/2) - EMA(CLOSE, N)
    - HULLMA = EMA(X, sqrt(N))
    - Signal = X - HULLMA
    - 归一化到[0, 1]

    因子特征：
    - Hull移动平均，更低延迟
    - 短期和长期趋势的差值
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.half_period = int(period / 2)
        self.sqrt_period = int(np.sqrt(period))

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        HullmaSignal实时计算
        """
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'ema_half': close,
                'ema_full': close,
                'ema_x': 0.0,
                'alpha_half': 2.0 / (self.half_period + 1),
                'alpha_full': 2.0 / (self.period + 1),
                'alpha_sqrt': 2.0 / (self.sqrt_period + 1),
                'signal_queue': deque(maxlen=self.period),
                'count': 0
            }
            return None

        state = self._states[symbol]
        state['count'] += 1

        # 更新EMA (half period)
        alpha_half = state['alpha_half']
        state['ema_half'] = alpha_half * close + (1 - alpha_half) * state['ema_half']

        # 更新EMA (full period)
        alpha_full = state['alpha_full']
        state['ema_full'] = alpha_full * close + (1 - alpha_full) * state['ema_full']

        # 需要足够数据
        if state['count'] < self.period:
            return None

        # 计算X
        x = 2.0 * state['ema_half'] - state['ema_full']

        # 更新EMA(X)
        alpha_sqrt = state['alpha_sqrt']
        state['ema_x'] = alpha_sqrt * x + (1 - alpha_sqrt) * state['ema_x']

        # 计算信号
        signal = x - state['ema_x']
        state['signal_queue'].append(signal)

        # 归一化 (0-1)
        if len(state['signal_queue']) >= 2:
            min_val = min(state['signal_queue'])
            max_val = max(state['signal_queue'])
            eps = 1e-9
            if max_val > min_val:
                result = (signal - min_val) / (max_val - min_val + eps)
            else:
                result = 0.5
        else:
            result = 0.5

        return result

    def __str__(self) -> str:
        return f"HullmaSignal({self.period})"
