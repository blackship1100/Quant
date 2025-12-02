#!/usr/bin/env python3
"""
Dc_v2因子 - Donchian Channel Signal (Normalized)
收盘价相对唐奇安通道中轨的标准化偏离
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DcV2Factor(BaseFactor):
    """Dc_v2因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算Dc_v2因子

        公式:
        UPPER = MAX(HIGH, N)
        LOWER = MIN(LOW, N)
        MIDDLE = (UPPER + LOWER) / 2
        Dc_v2 = (CLOSE - MIDDLE) / MIDDLE
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        close = market_data.close
        high = market_data.high
        low = market_data.low

        state['high_queue'].append(high)
        state['low_queue'].append(low)

        if len(state['high_queue']) < self.period:
            return None

        # 计算上下轨
        upper = max(state['high_queue'])
        lower = min(state['low_queue'])

        # 计算中轨
        middle = (upper + lower) / 2.0

        # 返回标准化的距离
        if middle > 1e-9:
            return (close - middle) / middle

        return None

    def reset(self):
        """重置状态"""
        self._states.clear()
