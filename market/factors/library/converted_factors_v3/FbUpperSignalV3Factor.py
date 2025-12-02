#!/usr/bin/env python3
"""
FbUpperSignal_v3因子 - 价格与Fibonacci上轨(4.236)距离
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FbUpperSignalV3Factor(BaseFactor):
    """
    FbUpperSignal_v3因子 - 价格与Fibonacci上轨(4.236)的距离信号

    原理：
    - TR=MAX(HIGH-LOW,ABS(HIGH-REF(CLOSE,1)),ABS(LOW-REF(CLOSE,1)))
    - ATR=MA(TR,N)
    - MIDDLE=MA(CLOSE,N)
    - UPPER3=MIDDLE+4.236*ATR
    - Signal=CLOSE-MIDDLE-4.236*ATR

    因子特征：
    - 测量价格与4.236倍ATR上轨的距离
    - 更宽的突破信号
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        FbUpperSignal_v3实时计算
        """
        high = market_data.high
        low = market_data.low
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'close_queue': deque(maxlen=self.period),
                'tr_queue': deque(maxlen=self.period),
                'signal_queue': deque(maxlen=self.period),
                'last_close': close
            }
            self._states[symbol]['high_queue'].append(high)
            self._states[symbol]['low_queue'].append(low)
            self._states[symbol]['close_queue'].append(close)
            return None

        state = self._states[symbol]

        # 计算TR
        tr1 = high - low
        tr2 = abs(high - state['last_close'])
        tr3 = abs(low - state['last_close'])
        tr = max(tr1, tr2, tr3)

        # 更新队列
        state['high_queue'].append(high)
        state['low_queue'].append(low)
        state['close_queue'].append(close)
        state['tr_queue'].append(tr)
        state['last_close'] = close

        # 需要足够数据
        if len(state['close_queue']) < self.period:
            return None

        # 计算ATR和MIDDLE
        atr = np.mean(state['tr_queue'])
        middle = np.mean(state['close_queue'])

        # 计算信号 = CLOSE - MIDDLE - 4.236 * ATR
        signal = close - middle - 4.236 * atr
        state['signal_queue'].append(signal)

        # 归一化 (0-1)
        if len(state['signal_queue']) >= 2:
            min_val = min(state['signal_queue'])
            max_val = max(state['signal_queue'])
            if max_val > min_val:
                result = (signal - min_val) / (max_val - min_val)
            else:
                result = 0.5
        else:
            result = 0.5

        return result

    def __str__(self) -> str:
        return f"FbUpperSignalV3({self.period})"
