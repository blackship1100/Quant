#!/usr/bin/env python3
"""
CvrV0因子 - 收益波动率比（成交量调整）
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CvrV0Factor(BaseFactor):
    """
    CvrV0因子

    原理：
    - pc = pct_change(close)
    - vol = STD(pc, n)
    - ret = SUM(pc, n)
    - volume_ratio = quote_volume / MA(quote_volume, n)
    - cvr = (ret / (vol + eps)) * volume_ratio
    - factor = MA(cvr, n)

    因子特征：
    - 收益波动率比，用成交量进行调整
    - 衡量风险调整后的收益
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        CvrV0增量计算
        """
        current_price = market_data.close
        current_volume = market_data.quote_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_price': None,
                'pct_changes': deque(maxlen=self.period),
                'volumes': deque(maxlen=self.period),
                'cvr_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['volumes'].append(current_volume)

        # 第一次调用，只记录价格
        if state['prev_price'] is None:
            state['prev_price'] = current_price
            return None

        # 计算pct_change
        pc = (current_price - state['prev_price']) / state['prev_price'] if state['prev_price'] != 0 else 0
        state['pct_changes'].append(pc)
        state['prev_price'] = current_price

        # 需要至少period个数据点
        if len(state['pct_changes']) < self.period:
            return None

        # 计算vol和ret
        vol = np.std(state['pct_changes'], ddof=0)
        ret = sum(state['pct_changes'])

        # 计算volume_ratio
        volume_ma = np.mean(state['volumes'])
        volume_ratio = current_volume / volume_ma if volume_ma != 0 else 1

        # 计算cvr
        eps = 1e-9
        cvr = (ret / (vol + eps)) * volume_ratio
        state['cvr_values'].append(cvr)

        # 需要period个cvr值才能计算MA
        if len(state['cvr_values']) < self.period:
            return None

        # 计算因子值
        result = np.mean(state['cvr_values'])

        return result

    def __str__(self) -> str:
        return f"CvrV0({self.period})"
