#!/usr/bin/env python3
"""
Bollcount_dem因子 - Demaker计数指标
基于Demaker指标的多空计数
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BollcountDemFactor(BaseFactor):
    """Bollcount_dem因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算Bollcount_dem因子

        公式:
        Demax = HIGH - REF(HIGH,1), IF(Demax>0, Demax, 0)
        Demin = REF(LOW,1) - LOW, IF(Demin>0, Demin, 0)
        MA_Demax = MA(Demax, N)
        MA_Demin = MA(Demin, N)
        Demaker = MA_Demax / (MA_Demax + MA_Demin)
        Count = IF(Demaker>0.7, 1, IF(Demaker<0.3, -1, 0))
        BollcountDem = SUM(Count, N)
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'demax_queue': deque(maxlen=self.period),
                'demin_queue': deque(maxlen=self.period),
                'count_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        high = market_data.high
        low = market_data.low

        if state['prev_high'] is None:
            state['prev_high'] = high
            state['prev_low'] = low
            return None

        # 计算Demax和Demin
        demax = high - state['prev_high']
        demax = max(demax, 0.0)

        demin = state['prev_low'] - low
        demin = max(demin, 0.0)

        state['demax_queue'].append(demax)
        state['demin_queue'].append(demin)

        # 更新前一个高低价
        state['prev_high'] = high
        state['prev_low'] = low

        if len(state['demax_queue']) < self.period:
            return None

        # 计算MA
        ma_demax = sum(state['demax_queue']) / len(state['demax_queue'])
        ma_demin = sum(state['demin_queue']) / len(state['demin_queue'])

        # 计算Demaker
        if ma_demax + ma_demin > 1e-9:
            demaker = ma_demax / (ma_demax + ma_demin)
        else:
            demaker = 0.5

        # 计算count
        if demaker > 0.7:
            count = 1
        elif demaker < 0.3:
            count = -1
        else:
            count = 0

        state['count_queue'].append(count)

        if len(state['count_queue']) < self.period:
            return None

        # 返回count的累计和
        return float(sum(state['count_queue']))

    def reset(self):
        """重置状态"""
        self._states.clear()
