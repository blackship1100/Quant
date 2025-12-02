#!/usr/bin/env python3
"""
DzcciUpperSignalV2因子 - CCI短期均线突破上轨的信号（0-1标准化）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DzcciUpperSignalV2Factor(BaseFactor):
    """
    DzcciUpperSignalV2因子

    原理：
    - tp = (high + low + close) / 3
    - ma = MA(tp, n)
    - md = MA(|tp - ma|, n)
    - cci = (tp - ma) / (0.015 * md + eps)
    - cci_middle = MA(cci, n)
    - cci_upper = cci_middle + 2 * STD(cci, n)
    - cci_ma = MA(cci, n/4)
    - signal = cci_ma - cci_upper
    - factor = scale_01(signal, n)

    因子特征：
    - CCI短期均线与上轨的差值，经过0-1标准化
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.short_period = max(1, int(period / 4))

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        DzcciUpperSignalV2增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'tps': deque(maxlen=self.period),
                'deviations': deque(maxlen=self.period),
                'cci_values': deque(maxlen=self.period),
                'cci_short': deque(maxlen=self.short_period),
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
        state['cci_short'].append(cci)

        if len(state['cci_values']) < self.period:
            return None

        # 计算cci_middle和cci_upper
        cci_middle = np.mean(state['cci_values'])
        cci_std = np.std(state['cci_values'], ddof=0)
        cci_upper = cci_middle + 2 * cci_std

        # 计算cci_ma（短期）
        if len(state['cci_short']) < self.short_period:
            return None

        cci_ma = np.mean(state['cci_short'])

        # 计算signal
        signal = cci_ma - cci_upper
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
        return f"DzcciUpperSignalV2({self.period})"
