#!/usr/bin/env python3
"""
CbrV1因子 - Copp * BBW * Corr 复合因子
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CbrV1Factor(BaseFactor):
    """
    CbrV1因子

    原理：
    - RC = 100 * ((close - close[n]) / close[n] + (close - close[2n]) / close[2n])
    - RC = MA(RC, n)
    - BBW = STD(close, n) / MA(close, n)
    - corr = CORREL(close, volume, n) + 1
    - corr = MA(corr, n)
    - factor = RC * BBW * corr

    因子特征：
    - 结合动量、波动率和成交量相关性的复合因子
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        CbrV1增量计算
        """
        current_price = market_data.close
        current_volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=2 * self.period),
                'volumes': deque(maxlen=self.period),
                'rc_values': deque(maxlen=self.period),
                'corr_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['prices'].append(current_price)
        state['volumes'].append(current_volume)

        # 需要至少2*period个数据点
        if len(state['prices']) < 2 * self.period:
            return None

        # 计算RC
        prices_list = list(state['prices'])
        price_n_ago = prices_list[-self.period - 1]
        price_2n_ago = prices_list[-2 * self.period]

        rc = 100 * ((current_price - price_n_ago) / price_n_ago +
                    (current_price - price_2n_ago) / price_2n_ago)

        state['rc_values'].append(rc)

        if len(state['rc_values']) < self.period:
            return None

        rc_ma = np.mean(state['rc_values'])

        # 计算BBW
        recent_prices = np.array(prices_list[-self.period:])
        median = np.mean(recent_prices)
        std = np.std(recent_prices, ddof=0)
        bbw = std / median if median != 0 else 0

        # 计算相关系数
        prices_array = np.array(prices_list[-self.period:])
        volumes_array = np.array(state['volumes'])

        if len(prices_array) == len(volumes_array) and len(prices_array) > 1:
            corr_coef = np.corrcoef(prices_array, volumes_array)[0, 1]
            if np.isnan(corr_coef):
                corr_coef = 0
        else:
            corr_coef = 0

        corr_val = corr_coef + 1
        state['corr_values'].append(corr_val)

        if len(state['corr_values']) < self.period:
            return None

        corr_ma = np.mean(state['corr_values'])

        # 计算最终因子
        result = rc_ma * bbw * corr_ma

        return result

    def __str__(self) -> str:
        return f"CbrV1({self.period})"
