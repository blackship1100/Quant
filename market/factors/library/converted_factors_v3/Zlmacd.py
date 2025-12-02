#!/usr/bin/env python3
"""Zlmacd因子 - Zero-Lag MACD指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ZlmacdFactor(BaseFactor):
    """
    ZLMACD因子 - 零滞后MACD指标

    原理：
    ZLMACD = (2*EMA(CLOSE,N1) - EMA(EMA(CLOSE,N1),N1)) - (2*EMA(CLOSE,N2) - EMA(EMA(CLOSE,N2),N2))
    其中 N2 = 5*N1

    因子值 = CLOSE / ZLMACD - 1

    ZLMACD使用DEMA而不是EMA，克服了MACD指标的滞后性问题
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period2 = 5 * period  # N2 = 5*N1
        self.alpha1 = 2.0 / (period + 1)
        self.alpha2 = 2.0 / (self.period2 + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'ema1': close,
                'ema_ema1': close,
                'ema2': close,
                'ema_ema2': close,
                'initialized': False
            }
            return None

        state = self._states[symbol]

        # 第一个DEMA: 2*EMA(CLOSE,N1) - EMA(EMA(CLOSE,N1),N1)
        ema1 = self.alpha1 * close + (1 - self.alpha1) * state['ema1']
        ema_ema1 = self.alpha1 * ema1 + (1 - self.alpha1) * state['ema_ema1']
        dema1 = 2 * ema1 - ema_ema1

        # 第二个DEMA: 2*EMA(CLOSE,N2) - EMA(EMA(CLOSE,N2),N2)
        ema2 = self.alpha2 * close + (1 - self.alpha2) * state['ema2']
        ema_ema2 = self.alpha2 * ema2 + (1 - self.alpha2) * state['ema_ema2']
        dema2 = 2 * ema2 - ema_ema2

        # ZLMACD = DEMA1 - DEMA2
        zlmacd = dema1 - dema2

        # 更新状态
        state['ema1'] = ema1
        state['ema_ema1'] = ema_ema1
        state['ema2'] = ema2
        state['ema_ema2'] = ema_ema2

        if not state['initialized']:
            state['initialized'] = True
            return None

        # 因子值 = CLOSE / ZLMACD - 1
        if abs(zlmacd) < 1e-9:
            return None

        return close / zlmacd - 1

    def reset(self):
        self._states.clear()
