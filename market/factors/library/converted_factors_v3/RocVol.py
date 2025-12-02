#!/usr/bin/env python3
"""
RocVol因子 - 成交量变化率
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RocVolFactor(BaseFactor):
    """
    RocVol因子 - 成交量变化率

    原始公式:
    N = 80
    RocVol = (VOLUME - REF(VOLUME,N)) / REF(VOLUME,N)
    
    RocVol 是 ROC 的成交量版本。如果 RocVol 上穿 0 则买入，下穿 0 则卖出。

    实现说明:
    - 使用deque保存历史成交量
    - 计算当前成交量相对于n周期前的百分比变化
    """

    def __init__(self, name: str, period: int = 80, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算RocVol因子"""
        volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'volumes': deque(maxlen=self.period + 1)
            }

        state = self._states[symbol]
        state['volumes'].append(volume)

        if len(state['volumes']) < self.period + 1:
            return None

        old_volume = state['volumes'][0]
        if abs(old_volume) < 1e-10:
            return 0.0

        result = (volume - old_volume) / old_volume
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
