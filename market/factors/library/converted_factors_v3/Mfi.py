#!/usr/bin/env python3
"""Mfi因子 - Money Flow Index资金流量指标"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MfiFactor(BaseFactor):
    """
    Mfi因子 - 资金流量指标

    原理：
    TYPICAL_PRICE = (HIGH + LOW + CLOSE) / 3
    MF = TYPICAL_PRICE * VOLUME
    MF_POS = SUM(IF(TYPICAL_PRICE >= TYPICAL_PRICE[1], MF, 0), N)
    MF_NEG = SUM(IF(TYPICAL_PRICE <= TYPICAL_PRICE[1], MF, 0), N)
    MFI = 100 - 100 / (1 + MF_POS / MF_NEG)

    类似RSI但使用典型价格和成交量
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        high = market_data.high
        low = market_data.low
        close = market_data.close
        volume = market_data.volume

        if symbol not in self._states:
            typical_price = (high + low + close) / 3.0
            self._states[symbol] = {
                'prev_typical': typical_price,
                'pos_window': deque(maxlen=self.period),
                'neg_window': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]
        typical_price = (high + low + close) / 3.0
        mf = typical_price * volume

        # 判断价格变化方向
        if typical_price >= state['prev_typical']:
            state['pos_window'].append(mf)
            state['neg_window'].append(0)
        if typical_price <= state['prev_typical']:
            state['pos_window'].append(0 if typical_price > state['prev_typical'] else mf)
            state['neg_window'].append(mf)

        state['prev_typical'] = typical_price

        if len(state['pos_window']) < self.period:
            return None

        mf_pos = sum(state['pos_window'])
        mf_neg = sum(state['neg_window'])

        if mf_neg < 1e-9:
            return 100.0

        # MFI = 100 - 100 / (1 + MF_POS / MF_NEG)
        return 100.0 - 100.0 / (1.0 + mf_pos / mf_neg)

    def reset(self):
        self._states.clear()
