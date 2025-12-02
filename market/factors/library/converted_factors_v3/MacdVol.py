#!/usr/bin/env python3
"""
MacdVol因子 - 成交量MACD

原始实现逻辑：
N1 = 2*n, N2 = 4*n, N3 = n
MACDV = EMA(VOLUME, N1) - EMA(VOLUME, N2)
SIGNAL = MA(MACDV, N3)
因子值 = MACDV / SIGNAL - 1
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MacdVolFactor(BaseFactor):
    """
    MacdVol因子 - 成交量MACD

    原理：
    将MACD的概念应用到成交量上
    N1 = 2*N, N2 = 4*N, N3 = N
    MACDV = EMA(VOLUME, N1) - EMA(VOLUME, N2)
    SIGNAL = MA(MACDV, N3)
    因子值 = MACDV / SIGNAL - 1

    因子特征：
    - 衡量成交量的动量变化
    - 正值：成交量增长
    - 负值：成交量萎缩
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.n1 = 2 * period
        self.n2 = 4 * period
        self.n3 = period

        self.alpha_short = 2.0 / (self.n1 + 1)
        self.alpha_long = 2.0 / (self.n2 + 1)

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """MacdVol增量计算"""
        current_volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'ema_vol_short': None,
                'ema_vol_long': None,
                'macdv_values': deque(maxlen=self.n3),
                'count': 0
            }
            return None

        state = self._states[symbol]

        if state['ema_vol_short'] is None:
            state['ema_vol_short'] = current_volume
        else:
            state['ema_vol_short'] = (self.alpha_short * current_volume +
                                      (1 - self.alpha_short) * state['ema_vol_short'])

        if state['ema_vol_long'] is None:
            state['ema_vol_long'] = current_volume
        else:
            state['ema_vol_long'] = (self.alpha_long * current_volume +
                                     (1 - self.alpha_long) * state['ema_vol_long'])

        state['count'] += 1
        if state['count'] < self.n2:
            return None

        macdv = state['ema_vol_short'] - state['ema_vol_long']
        state['macdv_values'].append(macdv)

        if len(state['macdv_values']) < self.n3:
            return None

        signal = sum(state['macdv_values']) / len(state['macdv_values'])
        if abs(signal) < 1e-8:
            return 0.0

        result = macdv / signal - 1.0
        return float(result)

    def reset(self):
        self._states.clear()
