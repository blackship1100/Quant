#!/usr/bin/env python3
"""FbLowerSignal因子 - Fibonacci Bands下轨信号"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FbLowerSignalFactor(BaseFactor):
    """
    FbLowerSignal因子 - 斐波那契带下轨信号

    原理：
    Signal = (MIDDLE - 1.618*ATR) - CLOSE
    归一化输出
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
                'signal_window': deque(maxlen=self.period),
                'prev_close': close
            }

        state = self._states[symbol]
        prev_close = state['prev_close']

        hl = high - low
        hc = abs(high - prev_close)
        lc = abs(low - prev_close)
        tr = max(hl, hc, lc)

        state['tr_window'].append(tr)
        state['close_window'].append(close)
        state['prev_close'] = close

        if len(state['tr_window']) < self.period:
            return None

        atr = sum(state['tr_window']) / len(state['tr_window'])
        middle = sum(state['close_window']) / len(state['close_window'])

        signal = middle - 1.618 * atr - close
        state['signal_window'].append(signal)

        if len(state['signal_window']) < self.period:
            return None

        # 归一化
        min_val = min(state['signal_window'])
        max_val = max(state['signal_window'])

        if max_val - min_val < 1e-9:
            return 0.5

        return (signal - min_val) / (max_val - min_val + 1e-9)

    def reset(self):
        self._states.clear()
