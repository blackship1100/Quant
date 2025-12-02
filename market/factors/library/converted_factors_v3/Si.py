#!/usr/bin/env python3
"""Si因子 - Swing Index摆动指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class SiFactor(BaseFactor):
    """
    Si因子 - 摆动指标

    原理：
    A = ABS(HIGH - CLOSE[1])
    B = ABS(LOW - CLOSE[1])
    C = ABS(HIGH - LOW[1])
    D = ABS(CLOSE[1] - OPEN[1])
    K = MAX(A, B)
    M = MAX(HIGH - LOW, N)
    R1 = A + 0.5*B + 0.25*D
    R2 = B + 0.5*A + 0.25*D
    R3 = C + 0.25*D
    R4 = IF((A>=B) & (A>=C), R1, R2)
    R = IF((C>=A) & (C>=B), R3, R4)
    Si = 50 * (CLOSE - CLOSE[1] + (CLOSE[1] - OPEN[1]) + 0.5*(CLOSE - OPEN)) / R * K / M

    用价格变化的加权平均反映价格趋势
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        high = market_data.high
        low = market_data.low
        close = market_data.close
        open_price = market_data.open

        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': close,
                'prev_low': low,
                'prev_open': open_price,
                'hl_window': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 计算各项
        A = abs(high - state['prev_close'])
        B = abs(low - state['prev_close'])
        C = abs(high - state['prev_low'])
        D = abs(state['prev_close'] - state['prev_open'])
        K = max(A, B)

        # 计算M = MAX(HIGH - LOW, N)
        hl = high - low
        state['hl_window'].append(hl)

        if len(state['hl_window']) < self.period:
            state['prev_close'] = close
            state['prev_low'] = low
            state['prev_open'] = open_price
            return None

        M = max(state['hl_window'])

        # 计算R
        R1 = A + 0.5 * B + 0.25 * D
        R2 = B + 0.5 * A + 0.25 * D
        R3 = C + 0.25 * D

        if (A >= B) and (A >= C):
            R4 = R1
        else:
            R4 = R2

        if (C >= A) and (C >= B):
            R = R3
        else:
            R = R4

        # 计算Si
        numerator = close - state['prev_close'] + (state['prev_close'] - state['prev_open']) + 0.5 * (close - open_price)

        if R < 1e-9 or M < 1e-9:
            state['prev_close'] = close
            state['prev_low'] = low
            state['prev_open'] = open_price
            return None

        si = 50.0 * numerator / R * K / M

        state['prev_close'] = close
        state['prev_low'] = low
        state['prev_open'] = open_price

        return si

    def reset(self):
        self._states.clear()
