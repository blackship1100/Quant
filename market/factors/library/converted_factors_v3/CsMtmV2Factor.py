#!/usr/bin/env python3
"""
CsMtmV2因子 - 价格、波动率、成交量复合动量因子
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CsMtmV2Factor(BaseFactor):
    """
    CsMtmV2因子

    原理：
    - c_mtm = MA(close / close[n] - 1, n)
    - std = STD(close, n)
    - s_mtm = MA(std / std[n], n)
    - v_mtm = MA(quote_volume / quote_volume[n], n)
    - factor = c_mtm * s_mtm * v_mtm

    因子特征：
    - 综合价格、波动率、成交量三个维度的动量
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        CsMtmV2增量计算
        """
        current_price = market_data.close
        current_volume = market_data.quote_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=2 * self.period),
                'volumes': deque(maxlen=2 * self.period),
                'c_mtm_values': deque(maxlen=self.period),
                's_mtm_values': deque(maxlen=self.period),
                'v_mtm_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['prices'].append(current_price)
        state['volumes'].append(current_volume)

        # 需要至少period+1个数据点
        if len(state['prices']) < self.period + 1:
            return None

        prices_list = list(state['prices'])
        volumes_list = list(state['volumes'])

        # 计算c_mtm
        price_n_ago = prices_list[-self.period - 1]
        c_mtm = current_price / price_n_ago - 1 if price_n_ago != 0 else 0
        state['c_mtm_values'].append(c_mtm)

        # 计算std和s_mtm
        recent_prices = np.array(prices_list[-self.period:])
        current_std = np.std(recent_prices, ddof=0)

        if len(state['prices']) >= 2 * self.period:
            old_prices = np.array(prices_list[-2 * self.period:-self.period])
            old_std = np.std(old_prices, ddof=0)
            s_mtm = current_std / old_std if old_std != 0 else 1
            state['s_mtm_values'].append(s_mtm)
        else:
            return None

        # 计算v_mtm
        volume_n_ago = volumes_list[-self.period - 1]
        v_mtm = current_volume / volume_n_ago if volume_n_ago != 0 else 1
        state['v_mtm_values'].append(v_mtm)

        # 需要period个值才能计算MA
        if (len(state['c_mtm_values']) < self.period or
            len(state['s_mtm_values']) < self.period or
            len(state['v_mtm_values']) < self.period):
            return None

        # 计算各MA
        c_mtm_ma = np.mean(state['c_mtm_values'])
        s_mtm_ma = np.mean(state['s_mtm_values'])
        v_mtm_ma = np.mean(state['v_mtm_values'])

        # 计算最终因子
        result = c_mtm_ma * s_mtm_ma * v_mtm_ma

        return result

    def __str__(self) -> str:
        return f"CsMtmV2({self.period})"
