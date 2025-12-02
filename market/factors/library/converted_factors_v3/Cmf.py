#!/usr/bin/env python3
"""
CMF因子 - Chaikin Money Flow
用CLV对成交量进行加权的资金流指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CmfFactor(BaseFactor):
    """CMF因子"""

    def __init__(self, name: str, period: int = 60, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算CMF因子

        公式:
        A = ((CLOSE-LOW)-(HIGH-CLOSE))*VOLUME/(HIGH-LOW)
        CMF = SUM(A, N) / SUM(VOLUME, N)
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'a_queue': deque(maxlen=self.period),
                'volume_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        close = market_data.close
        high = market_data.high
        low = market_data.low
        volume = market_data.volume

        # 计算A
        if high > low:
            a = ((close - low) - (high - close)) * volume / (high - low)
        else:
            a = 0.0

        state['a_queue'].append(a)
        state['volume_queue'].append(volume)

        if len(state['a_queue']) < self.period:
            return None

        # 计算CMF
        sum_a = sum(state['a_queue'])
        sum_volume = sum(state['volume_queue'])

        if sum_volume > 1e-9:
            return sum_a / sum_volume

        return None

    def reset(self):
        """重置状态"""
        self._states.clear()
