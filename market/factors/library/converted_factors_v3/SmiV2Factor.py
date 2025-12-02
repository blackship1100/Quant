#!/usr/bin/env python3
"""
Smi_v2因子 - 随机动量指标归一化版本
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class SmiV2Factor(BaseFactor):
    """
    Smi_v2因子 - 随机动量指标归一化版本

    原理：
    - 与SMI相同，但使用max/min替代mean
    - M = (MAX(high, n) + MIN(low, n)) / 2
    - D = close - M
    - DS = EMA(EMA(D, n), n)
    - DHL = EMA(EMA(MAX(high, n) - MIN(low, n), n), n)
    - SMI = 100 * DS / DHL
    - SMI_signal = MA(SMI, n)
    - 最后进行0-1归一化

    因子特征：
    - 类似KDJ的归一化处理
    - 值域0-1，更稳定
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Smi_v2增量计算

        与Smi类似，但使用max/min，并进行0-1归一化
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_window': deque(maxlen=self.period),
                'low_window': deque(maxlen=self.period),
                'ema_d': 0.0,
                'ds': 0.0,
                'ema_hl': 0.0,
                'dhl': 0.0,
                'smi_window': deque(maxlen=self.period),
                'signal_window': deque(maxlen=self.period),
                'initialized': False
            }

        state = self._states[symbol]

        # 添加到窗口
        state['high_window'].append(current_high)
        state['low_window'].append(current_low)

        # 需要足够数据
        if len(state['high_window']) < self.period:
            return None

        # 计算max_high和min_low（使用max/min而非mean）
        max_high = np.max(state['high_window'])
        min_low = np.min(state['low_window'])

        # 计算M和D
        m = (max_high + min_low) / 2
        d = current_close - m

        # 双重EWM
        if not state['initialized']:
            state['ema_d'] = d
            state['ds'] = d
            state['ema_hl'] = max_high - min_low
            state['dhl'] = max_high - min_low
            state['initialized'] = True
        else:
            state['ema_d'] = self.alpha * d + (1 - self.alpha) * state['ema_d']
            state['ds'] = self.alpha * state['ema_d'] + (1 - self.alpha) * state['ds']

            hl = max_high - min_low
            state['ema_hl'] = self.alpha * hl + (1 - self.alpha) * state['ema_hl']
            state['dhl'] = self.alpha * state['ema_hl'] + (1 - self.alpha) * state['dhl']

        # 计算SMI
        if state['dhl'] == 0:
            smi = 0.0
        else:
            smi = 100.0 * state['ds'] / state['dhl']

        # 添加到SMI窗口
        state['smi_window'].append(smi)

        # 需要足够数据计算signal
        if len(state['smi_window']) < self.period:
            return None

        # 计算SMI的MA
        signal = np.mean(state['smi_window'])

        # 添加到signal窗口用于归一化
        state['signal_window'].append(signal)

        if len(state['signal_window']) < self.period:
            return None

        # 0-1归一化
        signal_array = np.array(state['signal_window'])
        signal_min = np.min(signal_array)
        signal_max = np.max(signal_array)

        if signal_max - signal_min < eps:
            result = 0.5
        else:
            result = (signal - signal_min) / (eps + signal_max - signal_min)

        return result
