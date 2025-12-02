#!/usr/bin/env python3
"""
FiRsi因子 - Force Index RSI
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FiRsiFactor(BaseFactor):
    """
    FiRsi因子 - Force Index RSI

    原理：
    - FI = VOLUME * (CLOSE - CLOSE.shift(1))
    - DIFF = FI.diff()
    - UP = IF(DIFF > 0, DIFF, 0)
    - DOWN = IF(DIFF < 0, ABS(DIFF), 0)
    - A = SUM(UP, N)
    - B = SUM(DOWN, N)
    - RSI = A / (A + B)
    - Signal = EWM(RSI, N)

    因子特征：
    - 对Force Index应用RSI逻辑
    - 结合了量价和动量特征
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        FiRsi实时计算
        """
        close = market_data.close
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': close,
                'last_fi': 0.0,
                'up_queue': deque(maxlen=self.period),
                'down_queue': deque(maxlen=self.period),
                'ewm_rsi': 0.5,
                'alpha': 2.0 / (self.period + 1)
            }
            return None

        state = self._states[symbol]

        # 计算FI
        fi = volume * (close - state['last_close'])

        # 计算FI的变化
        diff = fi - state['last_fi']

        # 计算UP和DOWN
        up = max(0, diff)
        down = abs(min(0, diff))

        state['up_queue'].append(up)
        state['down_queue'].append(down)
        state['last_close'] = close
        state['last_fi'] = fi

        # 需要足够数据
        if len(state['up_queue']) < self.period:
            return None

        # 计算RSI
        sum_up = sum(state['up_queue'])
        sum_down = sum(state['down_queue'])
        eps = 1e-9
        rsi = sum_up / (sum_up + sum_down + eps)

        # EWM平滑
        alpha = state['alpha']
        state['ewm_rsi'] = alpha * rsi + (1 - alpha) * state['ewm_rsi']

        return state['ewm_rsi']

    def __str__(self) -> str:
        return f"FiRsi({self.period})"
