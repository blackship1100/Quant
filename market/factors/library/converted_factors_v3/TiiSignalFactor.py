#!/usr/bin/env python3
"""
TiiSignal因子 - TII信号线（Z-score归一化）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TiiSignalFactor(BaseFactor):
    """
    TiiSignal因子 - TII信号线（Z-score归一化）

    原理：
    - 计算TII = 100 * sumpos / (sumpos + sumneg)
    - TII_signal = EMA(TII, n/2)
    - 然后进行Z-score归一化

    因子特征：
    - TII的平滑信号线
    - Z-score归一化，均值0，标准差1
    - 衡量相对强度
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.m = int(1 + period / 2)
        self.alpha_signal = 2.0 / (int(period / 2) + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        TiiSignal增量计算

        计算TII，EMA平滑，Z-score归一化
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
                'signal_window': deque(maxlen=self.period),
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

        # 添加到窗口用于Z-score归一化
        state['signal_window'].append(state['tii_signal'])

        if len(state['signal_window']) < self.period:
            return None

        # Z-score归一化
        signal_array = np.array(state['signal_window'])
        signal_mean = np.mean(signal_array)
        signal_std = np.std(signal_array, ddof=0)

        if signal_std < eps:
            result = 0.0
        else:
            result = (state['tii_signal'] - signal_mean) / signal_std

        return result
