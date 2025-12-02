#!/usr/bin/env python3
"""
EnvLowerSignal因子 - 包络线下轨信号（Z-score标准化）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class EnvLowerSignalFactor(BaseFactor):
    """
    EnvLowerSignal因子

    原理：
    - lower = (1 - 0.05) * MA(close, n)
    - signal = lower - close
    - factor = zscore(signal, n)

    因子特征：
    - 包络线下轨与价格的差值，Z-score标准化
    - 使用5%的包络线参数
    """

    def __init__(self, name: str, period: int = 25, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        EnvLowerSignal增量计算
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=self.period),
                'signal_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['prices'].append(current_price)

        # 需要至少period个数据点
        if len(state['prices']) < self.period:
            return None

        # 计算lower
        ma = np.mean(state['prices'])
        lower = (1 - 0.05) * ma

        # 计算signal
        signal = lower - current_price
        state['signal_values'].append(signal)

        if len(state['signal_values']) < self.period:
            return None

        # 计算zscore
        signal_mean = np.mean(state['signal_values'])
        signal_std = np.std(state['signal_values'], ddof=0)

        if signal_std == 0:
            result = 0
        else:
            result = (signal - signal_mean) / signal_std

        return result

    def __str__(self) -> str:
        return f"EnvLowerSignal({self.period})"
