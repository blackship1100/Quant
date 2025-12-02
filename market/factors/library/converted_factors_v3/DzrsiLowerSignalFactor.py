#!/usr/bin/env python3
"""
DzrsiLowerSignal因子 - RSI下轨信号（Z-score标准化）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DzrsiLowerSignalFactor(BaseFactor):
    """
    DzrsiLowerSignal因子

    原理：
    - rtn = diff(close)
    - up = MAX(rtn, 0) * 1000
    - dn = MAX(-rtn, 0) * 1000
    - a = SUM(up, n)
    - b = SUM(dn, n)
    - rsi = a / (a + b + eps)
    - rsi_middle = MA(rsi, n)
    - rsi_lower = rsi_middle - 2 * STD(rsi, n)
    - rsi_ma = MA(rsi, n/2)
    - signal = rsi_lower - rsi_ma
    - factor = zscore(signal, n)

    因子特征：
    - RSI下轨与RSI短期均线的差值，Z-score标准化
    - 使用1000倍放大因子
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.short_period = int(period / 2)

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        DzrsiLowerSignal增量计算
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_price': None,
                'ups': deque(maxlen=self.period),
                'downs': deque(maxlen=self.period),
                'rsi_values': deque(maxlen=self.period),
                'rsi_short': deque(maxlen=self.short_period),
                'signal_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 第一次调用，只记录价格
        if state['prev_price'] is None:
            state['prev_price'] = current_price
            return None

        # 计算rtn
        rtn = current_price - state['prev_price']
        up = max(rtn, 0) * 1000
        down = max(-rtn, 0) * 1000

        state['ups'].append(up)
        state['downs'].append(down)
        state['prev_price'] = current_price

        # 需要至少period个数据点
        if len(state['ups']) < self.period:
            return None

        # 计算RSI
        a = sum(state['ups'])
        b = sum(state['downs'])
        eps = 1e-9
        rsi = a / (a + b + eps)

        state['rsi_values'].append(rsi)
        state['rsi_short'].append(rsi)

        if len(state['rsi_values']) < self.period:
            return None

        # 计算rsi_middle和rsi_lower
        rsi_middle = np.mean(state['rsi_values'])
        rsi_std = np.std(state['rsi_values'], ddof=0)
        rsi_lower = rsi_middle - 2 * rsi_std

        # 计算rsi_ma（短期）
        if len(state['rsi_short']) < self.short_period:
            return None

        rsi_ma = np.mean(state['rsi_short'])

        # 计算signal
        signal = rsi_lower - rsi_ma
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
        return f"DzrsiLowerSignal({self.period})"
