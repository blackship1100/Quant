#!/usr/bin/env python3
"""
V1因子 - 动量与波动率复合因子
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class V1Factor(BaseFactor):
    """
    V1因子 - 基于MTM和三种波动率的复合因子

    公式：
    mtm = close / close[n] - 1
    mtm_mean = MA(mtm, n)
    wd_atr = ATR(n) / MA(close, n)
    mtm_atr = MTM_ATR(n)
    mtm_atr_mean = MTM_MEAN_ATR(n)
    factor = mtm_mean * wd_atr * mtm_atr * mtm_atr_mean
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        close = market_data.close
        high = market_data.high
        low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period + 1),
                'high_window': deque(maxlen=self.period + 1),
                'low_window': deque(maxlen=self.period + 1),
                'mtm_window': deque(maxlen=self.period),
                'tr_window': deque(maxlen=self.period),
                'mtm_h_window': deque(maxlen=self.period + 1),
                'mtm_l_window': deque(maxlen=self.period + 1),
                'mtm_c_window': deque(maxlen=self.period + 1),
                'mtm_tr_window': deque(maxlen=self.period),
                'mtm_h_mean_window': deque(maxlen=self.period + 1),
                'mtm_l_mean_window': deque(maxlen=self.period + 1),
                'mtm_c_mean_window': deque(maxlen=self.period + 1),
                'mtm_mean_tr_window': deque(maxlen=self.period),
                'count': 0
            }

        state = self._states[symbol]
        state['close_window'].append(close)
        state['high_window'].append(high)
        state['low_window'].append(low)
        state['count'] += 1

        if state['count'] < self.period + 1:
            return None

        # Calculate MTM
        close_list = list(state['close_window'])
        high_list = list(state['high_window'])
        low_list = list(state['low_window'])

        mtm = close_list[-1] / close_list[0] - 1
        state['mtm_window'].append(mtm)

        # Calculate TR for price ATR
        c1 = high - low
        c2 = abs(high - close_list[-2])
        c3 = abs(low - close_list[-2])
        tr = max(c1, c2, c3)
        state['tr_window'].append(tr)

        # Calculate MTM for high, low, close
        mtm_h = high_list[-1] / high_list[0] - 1
        mtm_l = low_list[-1] / low_list[0] - 1
        mtm_c = close_list[-1] / close_list[0] - 1

        state['mtm_h_window'].append(mtm_h)
        state['mtm_l_window'].append(mtm_l)
        state['mtm_c_window'].append(mtm_c)

        if len(state['mtm_window']) < self.period:
            return None

        # MTM mean
        mtm_mean = sum(state['mtm_window']) / len(state['mtm_window'])

        # Price ATR
        atr = sum(state['tr_window']) / len(state['tr_window'])
        avg_price = sum(close_list) / len(close_list)
        wd_atr = atr / avg_price if avg_price != 0 else 0

        # MTM ATR
        mtm_h_list = list(state['mtm_h_window'])
        mtm_l_list = list(state['mtm_l_window'])
        mtm_c_list = list(state['mtm_c_window'])

        if len(mtm_c_list) >= 2:
            mtm_c1 = mtm_h_list[-1] - mtm_l_list[-1]
            mtm_c2 = abs(mtm_h_list[-1] - mtm_c_list[-2])
            mtm_c3 = abs(mtm_l_list[-1] - mtm_c_list[-2])
            mtm_tr = max(mtm_c1, mtm_c2, mtm_c3)
            state['mtm_tr_window'].append(mtm_tr)

        if len(state['mtm_tr_window']) < self.period:
            return None

        mtm_atr = sum(state['mtm_tr_window']) / len(state['mtm_tr_window'])

        # MTM mean ATR
        mtm_h_mean = sum(mtm_h_list[-self.period:]) / self.period
        mtm_l_mean = sum(mtm_l_list[-self.period:]) / self.period
        mtm_c_mean = sum(mtm_c_list[-self.period:]) / self.period

        state['mtm_h_mean_window'].append(mtm_h_mean)
        state['mtm_l_mean_window'].append(mtm_l_mean)
        state['mtm_c_mean_window'].append(mtm_c_mean)

        if len(state['mtm_c_mean_window']) >= 2:
            mtm_h_mean_list = list(state['mtm_h_mean_window'])
            mtm_l_mean_list = list(state['mtm_l_mean_window'])
            mtm_c_mean_list = list(state['mtm_c_mean_window'])

            mtm_mean_c1 = mtm_h_mean_list[-1] - mtm_l_mean_list[-1]
            mtm_mean_c2 = abs(mtm_h_mean_list[-1] - mtm_c_mean_list[-2])
            mtm_mean_c3 = abs(mtm_l_mean_list[-1] - mtm_c_mean_list[-2])
            mtm_mean_tr = max(mtm_mean_c1, mtm_mean_c2, mtm_mean_c3)
            state['mtm_mean_tr_window'].append(mtm_mean_tr)

        if len(state['mtm_mean_tr_window']) < self.period:
            return None

        mtm_atr_mean = sum(state['mtm_mean_tr_window']) / len(state['mtm_mean_tr_window'])

        # Final factor
        return mtm_mean * wd_atr * mtm_atr * mtm_atr_mean
