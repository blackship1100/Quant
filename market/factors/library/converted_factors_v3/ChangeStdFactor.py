#!/usr/bin/env python3
"""
ChangeStd因子 - 收益率与波动率的乘积
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ChangeStdFactor(BaseFactor):
    """
    ChangeStd因子

    原理：
    - rtn = pct_change(close)
    - factor = pct_change(close, n) * STD(rtn, n)

    因子特征：
    - 结合动量和波动率
    - 高收益且高波动时值较大
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        ChangeStd增量计算
        """
        current_price = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prices': deque(maxlen=self.period + 1),
                'returns': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['prices'].append(current_price)

        # 需要至少2个价格点才能计算收益率
        if len(state['prices']) < 2:
            return None

        # 计算当前收益率
        prev_price = list(state['prices'])[-2]
        current_return = (current_price - prev_price) / prev_price if prev_price != 0 else 0
        state['returns'].append(current_return)

        # 需要至少period+1个价格点才能计算n期收益率
        if len(state['prices']) < self.period + 1:
            return None

        # 计算n期收益率
        prices_list = list(state['prices'])
        price_n_ago = prices_list[-self.period - 1]
        pct_change_n = (current_price - price_n_ago) / price_n_ago if price_n_ago != 0 else 0

        # 计算收益率的标准差
        if len(state['returns']) < self.period:
            return None

        returns_std = np.std(state['returns'], ddof=0)

        # 计算因子值
        result = pct_change_n * returns_std

        return result

    def __str__(self) -> str:
        return f"ChangeStd({self.period})"
