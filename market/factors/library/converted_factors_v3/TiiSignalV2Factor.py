#!/usr/bin/env python3
"""
TiiSignal_v2因子 - TII信号差值（0-1归一化）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TiiSignalV2Factor(BaseFactor):
    """
    TiiSignal_v2因子 - TII信号差值（0-1归一化）

    原理：
    - 计算TII = 100 * sumpos / (sumpos + sumneg)
    - TII_signal = EMA(TII, n/2)
    - TII_signal_diff = TII - TII_signal
    - 然后进行0-1归一化

    因子特征：
    - TII与其信号线的差值
    - 0-1归一化，更稳定
    - 捕捉TII的短期偏离
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.m = int(1 + period / 2)
        self.alpha_signal = 2.0 / (int(period / 2) + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        TiiSignal_v2增量计算

        计算TII，EMA平滑，差值，0-1归一化
        """
        current_close = market_data.close
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period),
                'devpos_window': deque(maxlen=self.m),
                'devneg_window': deque(maxlen=self.m),
                'tii_signal': 50.0,
                'signal_diff_window': deque(maxlen=self.period),
                'initialized': False
            }

        state = self._states[symbol]

        # 添加close
        state['close_window'].append(current_close)

        # 需要足够数据计算MA
        if len(state['close_window']) < self.period:
            return None

        # 计算close_ma
        close_ma = np.mean(state['close_window'])

        # 计算dev
        dev = current_close - close_ma
        devpos = max(0, dev)
        devneg = max(0, -dev)

        # 添加到窗口
        state['devpos_window'].append(devpos)
        state['devneg_window'].append(devneg)

        # 需要足够数据
        if len(state['devpos_window']) < self.m:
            return None

        # 计算sumpos和sumneg
        sumpos = sum(state['devpos_window'])
        sumneg = sum(state['devneg_window'])

        # 计算TII
        if sumpos + sumneg < eps:
            tii = 50.0
        else:
            tii = 100.0 * sumpos / (sumpos + sumneg)

        # 计算TII_signal (EMA)
        if not state['initialized']:
            state['tii_signal'] = tii
            state['initialized'] = True
        else:
            state['tii_signal'] = self.alpha_signal * tii + (1 - self.alpha_signal) * state['tii_signal']

        # 计算差值
        signal_diff = tii - state['tii_signal']

        # 添加到窗口用于0-1归一化
        state['signal_diff_window'].append(signal_diff)

        if len(state['signal_diff_window']) < self.period:
            return None

        # 0-1归一化
        diff_array = np.array(state['signal_diff_window'])
        diff_min = np.min(diff_array)
        diff_max = np.max(diff_array)

        if diff_max - diff_min < eps:
            result = 0.5
        else:
            result = (signal_diff - diff_min) / (eps + diff_max - diff_min)

        return result
