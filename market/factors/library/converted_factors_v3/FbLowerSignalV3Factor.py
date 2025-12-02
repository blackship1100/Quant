#!/usr/bin/env python3
"""
FbLowerSignalV3因子 - Fibonacci带下轨3信号（0-1标准化）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FbLowerSignalV3Factor(BaseFactor):
    """
    FbLowerSignalV3因子

    原理：
    - TR = MAX(high - low, |high - close_prev|, |low - close_prev|)
    - ATR = MA(TR, n)
    - MIDDLE = MA(close, n)
    - LOWER3 = MIDDLE - 4.236 * ATR
    - signal = LOWER3 - close
    - factor = scale_01(signal, n)

    因子特征：
    - Fibonacci带下轨3（使用4.236倍ATR）
    - 0-1标准化
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        FbLowerSignalV3增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'tr_values': deque(maxlen=self.period),
                'closes': deque(maxlen=self.period),
                'signal_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 第一次调用，只记录价格
        if state['prev_close'] is None:
            state['prev_close'] = market_data.close
            state['closes'].append(market_data.close)
            return None

        # 计算TR
        tr1 = market_data.high - market_data.low
        tr2 = abs(market_data.high - state['prev_close'])
        tr3 = abs(market_data.low - state['prev_close'])
        tr = max(tr1, tr2, tr3)

        state['tr_values'].append(tr)
        state['closes'].append(market_data.close)
        state['prev_close'] = market_data.close

        # 需要至少period个数据点
        if len(state['tr_values']) < self.period:
            return None

        # 计算ATR
        atr = np.mean(state['tr_values'])

        # 计算MIDDLE
        middle = np.mean(state['closes'])

        # 计算LOWER3
        lower3 = middle - 4.236 * atr

        # 计算signal
        signal = lower3 - market_data.close
        state['signal_values'].append(signal)

        if len(state['signal_values']) < self.period:
            return None

        # 计算scale_01
        signal_min = min(state['signal_values'])
        signal_max = max(state['signal_values'])

        if signal_max == signal_min:
            result = 0.5
        else:
            result = (signal - signal_min) / (signal_max - signal_min)

        return result

    def __str__(self) -> str:
        return f"FbLowerSignalV3({self.period})"
