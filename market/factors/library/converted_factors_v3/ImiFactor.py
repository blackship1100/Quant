#!/usr/bin/env python3
"""
Imi因子 - Intraday Momentum Index
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ImiFactor(BaseFactor):
    """
    Imi因子 - Intraday Momentum Index

    原理：
    - INC = IF(CLOSE > OPEN, CLOSE - OPEN, 0)
    - DEC = IF(OPEN > CLOSE, OPEN - CLOSE, 0)
    - INC_SUM = SUM(INC, N)
    - DEC_SUM = SUM(DEC, N)
    - IMI = INC_SUM / (INC_SUM + DEC_SUM)

    因子特征：
    - 盘中动量指标
    - 类似RSI但使用开盘和收盘价
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Imi实时计算
        """
        open_price = market_data.open
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'inc_queue': deque(maxlen=self.period),
                'dec_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算INC和DEC
        if close > open_price:
            inc = close - open_price
            dec = 0.0
        elif open_price > close:
            inc = 0.0
            dec = open_price - close
        else:
            inc = 0.0
            dec = 0.0

        # 更新队列
        state['inc_queue'].append(inc)
        state['dec_queue'].append(dec)

        # 需要足够数据
        if len(state['inc_queue']) < self.period:
            return None

        # 计算SUM
        inc_sum = sum(state['inc_queue'])
        dec_sum = sum(state['dec_queue'])

        # 计算IMI
        eps = 1e-9
        imi = inc_sum / (inc_sum + dec_sum + eps)

        return imi

    def __str__(self) -> str:
        return f"Imi({self.period})"
