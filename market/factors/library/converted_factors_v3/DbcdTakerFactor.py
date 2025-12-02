#!/usr/bin/env python3
"""
DbcdTaker因子 - BIAS与主买成交量比例的复合因子
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DbcdTakerFactor(BaseFactor):
    """
    DbcdTaker因子

    原理：
    - ma = MA(close, n)
    - bias = (close - ma) / ma * 100
    - bias_dif = bias - bias[3n]
    - buy_volume = SUM(taker_buy_quote_volume, n)
    - volume = SUM(quote_volume, n)
    - factor = MA(bias_dif, 3n+2) * (buy_volume / volume)

    因子特征：
    - 结合价格偏离和主买力量
    - 使用3倍周期进行bias比较
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        DbcdTaker增量计算
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=self.period),
                'bias_values': deque(maxlen=3 * self.period),
                'bias_dif_values': deque(maxlen=3 * self.period + 2),
                'taker_buy_vols': deque(maxlen=self.period),
                'quote_vols': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['prices'].append(current_price)
        state['taker_buy_vols'].append(market_data.taker_buy_quote_asset_volume)
        state['quote_vols'].append(market_data.quote_volume)

        # 需要至少period个数据点计算bias
        if len(state['prices']) < self.period:
            return None

        # 计算bias
        ma = np.mean(state['prices'])
        bias = (current_price - ma) / ma * 100 if ma != 0 else 0
        state['bias_values'].append(bias)

        # 需要至少3*period个bias值才能计算bias_dif
        if len(state['bias_values']) < 3 * self.period:
            return None

        # 计算bias_dif
        bias_list = list(state['bias_values'])
        bias_3n_ago = bias_list[-3 * self.period]
        bias_dif = bias - bias_3n_ago
        state['bias_dif_values'].append(bias_dif)

        # 需要至少3*period+2个bias_dif值才能计算MA
        if len(state['bias_dif_values']) < 3 * self.period + 2:
            return None

        # 计算bias_dif的MA
        bias_dif_ma = np.mean(state['bias_dif_values'])

        # 计算成交量比例
        buy_volume = sum(state['taker_buy_vols'])
        total_volume = sum(state['quote_vols'])

        volume_ratio = buy_volume / total_volume if total_volume != 0 else 0

        # 计算最终因子
        result = bias_dif_ma * volume_ratio

        return result

    def __str__(self) -> str:
        return f"DbcdTaker({self.period})"
