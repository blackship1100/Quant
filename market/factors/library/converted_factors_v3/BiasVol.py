#!/usr/bin/env python3
"""
BiasVol因子 - Volume Bias (成交量乖离率)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BiasVolFactor(BaseFactor):
    """
    BiasVol因子

    原始公式:
    BIASVOL(N) = (VOLUME - MA(VOLUME, N)) / MA(VOLUME, N)

    实现说明:
    成交量相对于移动平均的偏离度
    """

    def __init__(self, name: str, period: int = 6, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        volume = market_data.volume

        if volume is None or volume < 0:
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'volume_history': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['volume_history'].append(volume)

        if len(state['volume_history']) < self.period:
            return None

        # 计算移动平均
        ma_volume = sum(state['volume_history']) / len(state['volume_history'])

        if ma_volume == 0:
            return None

        bias_vol = (volume - ma_volume) / ma_volume

        return bias_vol

    def reset(self):
        """重置状态"""
        self._states.clear()
