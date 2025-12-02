#!/usr/bin/env python3
"""
KcUpperSignal因子 - Keltner Channel上轨突破信号
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KcUpperSignalFactor(BaseFactor):
    """
    KcUpperSignal因子 - Keltner Channel上轨突破信号

    原理：
    - TR = MAX(HIGH-LOW, ABS(HIGH-CLOSE.shift(1)), ABS(LOW-CLOSE.shift(1)))
    - ATR = MA(TR, N)
    - MIDDLE = EMA(CLOSE, N)
    - UPPER = MIDDLE + 2*ATR
    - Signal = CLOSE - MIDDLE - 2*ATR
    - 归一化到[0, 1]

    因子特征：
    - 测量价格与上轨的距离
    - 突破信号
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        KcUpperSignal实时计算
        """
        high = market_data.high
        low = market_data.low
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': close,
                'tr_queue': deque(maxlen=self.period),
                'ema_close': close,
                'alpha': 2.0 / (self.period + 1),
                'signal_queue': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 计算TR
        tr1 = high - low
        tr2 = abs(high - state['last_close'])
        tr3 = abs(low - state['last_close'])
        tr = max(tr1, tr2, tr3)

        # 更新队列和EMA
        state['tr_queue'].append(tr)
        alpha = state['alpha']
        state['ema_close'] = alpha * close + (1 - alpha) * state['ema_close']
        state['last_close'] = close

        # 需要足够数据
        if len(state['tr_queue']) < self.period:
            return None

        # 计算ATR和MIDDLE
        atr = np.mean(state['tr_queue'])
        middle = state['ema_close']

        # 计算信号 = CLOSE - MIDDLE - 2*ATR
        signal = close - middle - 2.0 * atr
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
        return f"KcUpperSignal({self.period})"
