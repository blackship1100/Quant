#!/usr/bin/env python3
"""
KcSignal因子 - Keltner Channel位置信号
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KcSignalFactor(BaseFactor):
    """
    KcSignal因子 - Keltner Channel位置信号

    原理：
    - TR = MAX(HIGH-LOW, ABS(HIGH-CLOSE.shift(1)), ABS(LOW-CLOSE.shift(1)))
    - ATR = MA(TR, N)
    - MIDDLE = EMA(CLOSE, N)
    - Signal = (CLOSE - MIDDLE + 2*ATR) / (4*ATR)

    因子特征：
    - 价格在通道中的相对位置
    - 归一化到通道宽度
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        KcSignal实时计算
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
                'alpha': 2.0 / (self.period + 1)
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

        # 计算信号 = (CLOSE - MIDDLE + 2*ATR) / (4*ATR)
        eps = 1e-9
        signal = (close - middle + 2.0 * atr) / (4.0 * atr + eps)

        return signal

    def __str__(self) -> str:
        return f"KcSignal({self.period})"
