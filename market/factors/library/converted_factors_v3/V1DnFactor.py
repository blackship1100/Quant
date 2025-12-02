#!/usr/bin/env python3
"""
V1Dn因子 - V1下轨因子
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class V1DnFactor(BaseFactor):
    """
    V1Dn因子 - V1下轨因子

    公式：
    indicator = mtm_mean * wd_atr * mtm_atr * mtm_atr_mean
    median = MA(indicator, n)
    std = STD(indicator, n)
    z_score = abs(indicator - median) / std
    m1 = max(z_score, n).shift(1)
    dn1 = median - std * m1
    factor = (dn1 - indicator) * 1e8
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
                'indicator_window': deque(maxlen=self.period),
                'z_score_window': deque(maxlen=self.period),
                'prev_m1': None,
                'count': 0
            }

        state = self._states[symbol]
        state['close_window'].append(close)
        state['high_window'].append(high)
        state['low_window'].append(low)
        state['count'] += 1

        if state['count'] < self.period + 1:
            return None

        # Same V1 calculation
        close_list = list(state['close_window'])
        high_list = list(state['high_window'])
        low_list = list(state['low_window'])

        mtm = close_list[-1] / close_list[0] - 1
        state['mtm_window'].append(mtm)

        c1 = high - low
        c2 = abs(high - close_list[-2])
        c3 = abs(low - close_list[-2])
        tr = max(c1, c2, c3)
        state['tr_window'].append(tr)

        mtm_h = high_list[-1] / high_list[0] - 1
        mtm_l = low_list[-1] / low_list[0] - 1
        mtm_c = close_list[-1] / close_list[0] - 1

        state['mtm_h_window'].append(mtm_h)
        state['mtm_l_window'].append(mtm_l)
        state['mtm_c_window'].append(mtm_c)

        if len(state['mtm_window']) < self.period:
            return None

        mtm_mean = sum(state['mtm_window']) / len(state['mtm_window'])
        atr = sum(state['tr_window']) / len(state['tr_window'])
        avg_price = sum(close_list) / len(close_list)
        wd_atr = atr / avg_price if avg_price != 0 else 0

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

        indicator = mtm_mean * wd_atr * mtm_atr * mtm_atr_mean
        state['indicator_window'].append(indicator)

        if len(state['indicator_window']) < self.period:
            return None

        # Calculate median and std
        ind_list = list(state['indicator_window'])
        median = sum(ind_list) / len(ind_list)
        variance = sum((x - median) ** 2 for x in ind_list) / len(ind_list)
        std = variance ** 0.5

        if std == 0:
            return 0.0

        # Z-score
        z_score = abs(indicator - median) / std
        state['z_score_window'].append(z_score)

        if len(state['z_score_window']) < self.period:
            return None

        # Max of z_score shifted by 1
        m1 = state['prev_m1'] if state['prev_m1'] is not None else max(state['z_score_window'])
        state['prev_m1'] = max(state['z_score_window'])

        # Calculate dn1
        dn1 = median - std * m1

        return (dn1 - indicator) * 1e8
