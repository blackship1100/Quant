#!/usr/bin/env python3
"""FbLower因子 - Fibonacci Bands下轨"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FbLowerFactor(BaseFactor):
    """
    FbLower因子 - 斐波那契带下轨

    原理：
    TR = MAX(HIGH-LOW, ABS(HIGH-CLOSE[1]), ABS(LOW-CLOSE[1]))
    ATR = MA(TR, N)
    MIDDLE = MA(CLOSE, N)
    LOWER = MIDDLE - 1.618 * ATR

    使用斐波那契因子1.618构造下轨，输出归一化值
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        high = market_data.high
        low = market_data.low
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period),
                'tr_window': deque(maxlen=self.period),
                'lower_window': deque(maxlen=self.period),
                'prev_close': close
            }

        state = self._states[symbol]
        prev_close = state['prev_close']

        # 计算True Range
        hl = high - low
        hc = abs(high - prev_close)
        lc = abs(low - prev_close)
        tr = max(hl, hc, lc)

        state['tr_window'].append(tr)
        state['close_window'].append(close)
        state['prev_close'] = close

        if len(state['tr_window']) < self.period:
            return None

        # ATR和MIDDLE
        atr = sum(state['tr_window']) / len(state['tr_window'])
        middle = sum(state['close_window']) / len(state['close_window'])

        # LOWER = MIDDLE - 1.618 * ATR
        lower = middle - 1.618 * atr

        state['lower_window'].append(lower)

        if len(state['lower_window']) < self.period:
            return None

        # 归一化到[0,1]
        min_val = min(state['lower_window'])
        max_val = max(state['lower_window'])

        if max_val - min_val < 1e-9:
            return 0.5

        return (lower - min_val) / (max_val - min_val + 1e-9)

    def reset(self):
        self._states.clear()
