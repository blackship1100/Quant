#!/usr/bin/env python3
"""
DzcciUpperSignal因子 - 价格突破CCI上轨的信号（0-1标准化）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DzcciUpperSignalFactor(BaseFactor):
    """
    DzcciUpperSignal因子

    原理：
    - tp = (high + low + close) / 3
    - ma = MA(tp, n)
    - md = MA(|tp - ma|, n)
    - cci = (tp - ma) / (0.015 * md + eps)
    - cci_middle = MA(cci, n)
    - cci_upper = cci_middle + 2 * STD(cci, n)
    - signal = close - cci_upper
    - factor = scale_01(signal, n)

    因子特征：
    - 价格与CCI上轨的差值，经过0-1标准化
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        DzcciUpperSignal增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'tps': deque(maxlen=self.period),
                'deviations': deque(maxlen=self.period),
                'cci_values': deque(maxlen=self.period),
                'signal_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算tp
        tp = (market_data.high + market_data.low + market_data.close) / 3
        state['tps'].append(tp)

        if len(state['tps']) < self.period:
            return None

        # 计算ma
        ma = np.mean(state['tps'])

        # 计算md
        deviation = abs(tp - ma)
        state['deviations'].append(deviation)

        if len(state['deviations']) < self.period:
            return None

        md = np.mean(state['deviations'])

        # 计算cci
        eps = 1e-9
        cci = (tp - ma) / (0.015 * md + eps)
        state['cci_values'].append(cci)

        if len(state['cci_values']) < self.period:
            return None

        # 计算cci_middle和cci_upper
        cci_middle = np.mean(state['cci_values'])
        cci_std = np.std(state['cci_values'], ddof=0)
        cci_upper = cci_middle + 2 * cci_std

        # 计算signal
        signal = market_data.close - cci_upper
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
        return f"DzcciUpperSignal({self.period})"
