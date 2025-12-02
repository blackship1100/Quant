#!/usr/bin/env python3
"""
Bop因子 - Balance of Power (多空力量平衡)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BopFactor(BaseFactor):
    """
    Bop因子

    原始公式:
    BOP = MA((CLOSE - OPEN) / (HIGH - LOW), N)

    实现说明:
    衡量收盘价与开盘价的距离占最高价与最低价距离的比例，反映多空力量对比
    BOP > 0表示多头占优，BOP < 0表示空头占优
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close
        open_price = market_data.open
        high = market_data.high
        low = market_data.low

        if None in (close, open_price, high, low):
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'bop_history': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算BOP原始值
        hl = high - low
        if hl == 0:
            bop_raw = 0.0
        else:
            bop_raw = (close - open_price) / hl

        state['bop_history'].append(bop_raw)

        if len(state['bop_history']) < self.period:
            return None

        # 计算移动平均
        bop = sum(state['bop_history']) / len(state['bop_history'])

        return bop

    def reset(self):
        """重置状态"""
        self._states.clear()
