#!/usr/bin/env python3
"""
Stc因子 - 随机趋势指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class StcFactor(BaseFactor):
    """
    Stc因子 - 随机趋势指标（Schaff Trend Cycle）

    原理：
    - 结合MACD和KDJ的思想
    - MACDX = EMA(close, n) - EMA(close, 2*n)
    - FK = 100 * (MACDX - MIN(MACDX, 1.5*n)) / (MAX(MACDX, 1.5*n) - MIN(MACDX, 1.5*n))
    - FD = MA(FK, 1.5*n)
    - SK = 100 * (FD - MIN(FD, 1.5*n)) / (MAX(FD, 1.5*n) - MIN(FD, 1.5*n))
    - STC = MA(SK, n)

    因子特征：
    - 双重随机化处理
    - >75超买，<25超卖
    - 趋势与动量结合
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.n1 = period
        self.n2 = int(1.5 * period)
        self.alpha1 = 2.0 / (self.n1 + 1)
        self.alpha2 = 2.0 / (2 * self.n1 + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Stc增量计算

        多层EWM和rolling min/max处理
        """
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'ema1': current_close,
                'ema2': current_close,
                'macdx_window': deque(maxlen=self.n2),
                'fk': 50.0,
                'fd_window': deque(maxlen=self.n2),
                'sk': 50.0,
                'sk_window': deque(maxlen=self.n1),
                'initialized': False
            }
            return None

        state = self._states[symbol]

        # 计算EMA
        if not state['initialized']:
            state['ema1'] = current_close
            state['ema2'] = current_close
            state['initialized'] = True
        else:
            state['ema1'] = self.alpha1 * current_close + (1 - self.alpha1) * state['ema1']
            state['ema2'] = self.alpha2 * current_close + (1 - self.alpha2) * state['ema2']

        # 计算MACDX
        macdx = state['ema1'] - state['ema2']
        state['macdx_window'].append(macdx)

        # 需要足够数据
        if len(state['macdx_window']) < self.n2:
            return None

        # 计算FK
        macdx_array = np.array(state['macdx_window'])
        v1 = np.min(macdx_array)
        v2 = np.max(macdx_array) - v1

        if v2 > 0:
            fk = (macdx - v1) / v2 * 100.0
            state['fk'] = fk
        else:
            fk = state['fk']

        # 计算FD (rolling mean of FK)
        state['fd_window'].append(fk)

        if len(state['fd_window']) < self.n2:
            return None

        fd = np.mean(state['fd_window'])

        # 计算SK
        fd_array = np.array(state['fd_window'])
        v3 = np.min(fd_array)
        v4 = np.max(fd_array) - v3

        if v4 > 0:
            sk = (fd - v3) / v4 * 100.0
            state['sk'] = sk
        else:
            sk = state['sk']

        # 计算STC (rolling mean of SK)
        state['sk_window'].append(sk)

        if len(state['sk_window']) < self.n1:
            return None

        result = np.mean(state['sk_window'])

        return result
