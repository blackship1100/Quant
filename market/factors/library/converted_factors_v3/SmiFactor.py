#!/usr/bin/env python3
"""
Smi因子 - 随机动量指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class SmiFactor(BaseFactor):
    """
    Smi因子 - 随机动量指标（Stochastic Momentum Index）

    原理：
    - 类似KDJ，但使用价格偏离中点的距离
    - M = (MAX(high, n) + MIN(low, n)) / 2
    - D = close - M
    - DS = EMA(EMA(D, n), n)
    - DHL = EMA(EMA(MAX(high, n) - MIN(low, n), n), n)
    - SMI = 100 * DS / DHL
    - SMI_MA = MA(SMI, n)

    因子特征：
    - 衡量价格在高低区间的动量
    - 双重平滑减少噪音
    - 取MA进一步平滑
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Smi增量计算

        维护high/low窗口，双重EWM平滑，最后rolling MA
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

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
                'initialized': False
            }

        state = self._states[symbol]

        # 添加到窗口
        state['high_window'].append(current_high)
        state['low_window'].append(current_low)

        # 需要足够数据
        if len(state['high_window']) < self.period:
            return None

        # 计算max_high和min_low
        max_high = np.mean(state['high_window'])
        min_low = np.mean(state['low_window'])

        # 计算M和D
        m = (max_high + min_low) / 2
        d = current_close - m

        # 双重EWM: DS = EMA(EMA(D, n), n)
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

        # 需要足够数据计算MA
        if len(state['smi_window']) < self.period:
            return None

        # 计算SMI的MA
        result = np.mean(state['smi_window'])

        return result
