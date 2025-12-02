#!/usr/bin/env python3
"""
VwapBbw因子 - VWAP Bollinger Bandwidth
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class VwapBbwFactor(BaseFactor):
    """
    VwapBbw因子 - VWAP Bollinger Bandwidth

    公式：
    vwap = quote_volume / volume
    vwap_chg = vwap.pct_change(n)
    width = std(close, n) * 2
    avg = MA(close, n)
    top = avg + width
    bot = avg - width
    bbw = top / bot
    bbw_chg = bbw.pct_change(n)
    成交额归一 = quote_volume / MA(quote_volume, n)
    feature = (vwap_chg * bbw_chg) / 成交额归一
    factor = sum(feature, n)
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        quote_volume = market_data.quote_volume
        volume = market_data.volume

        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period),
                'vwap_window': deque(maxlen=self.period + 1),
                'bbw_window': deque(maxlen=self.period + 1),
                'qv_window': deque(maxlen=self.period),
                'feature_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]
        state['close_window'].append(close)
        state['qv_window'].append(quote_volume)
        state['count'] += 1

        if volume == 0:
            return None

        # Calculate vwap
        vwap = quote_volume / volume
        state['vwap_window'].append(vwap)

        if state['count'] < self.period:
            return None

        # Calculate BBW
        close_list = list(state['close_window'])
        avg = sum(close_list) / len(close_list)
        variance = sum((x - avg) ** 2 for x in close_list) / len(close_list)
        std = variance ** 0.5
        width = std * 2
        top = avg + width
        bot = avg - width

        if bot == 0:
            return None

        bbw = top / bot
        state['bbw_window'].append(bbw)

        if len(state['vwap_window']) < self.period + 1 or len(state['bbw_window']) < self.period + 1:
            return None

        # Calculate vwap_chg and bbw_chg
        vwap_list = list(state['vwap_window'])
        bbw_list = list(state['bbw_window'])

        vwap_old = vwap_list[0]
        bbw_old = bbw_list[0]

        if vwap_old == 0 or bbw_old == 0:
            return None

        vwap_chg = vwap / vwap_old - 1
        bbw_chg = bbw / bbw_old - 1

        # Calculate 成交额归一
        qv_mean = sum(state['qv_window']) / len(state['qv_window'])
        if qv_mean == 0:
            return None

        qv_norm = quote_volume / qv_mean

        if qv_norm == 0:
            return None

        # Calculate feature
        feature = (vwap_chg * bbw_chg) / qv_norm
        state['feature_window'].append(feature)

        if len(state['feature_window']) < self.period:
            return None

        return sum(state['feature_window'])
