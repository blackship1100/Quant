#!/usr/bin/env python3
"""
MagicCci_v2因子 - CCI指标的改进版本
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MagicCci_v2Factor(BaseFactor):
    """
    MagicCci_v2因子

    原始公式:
    hma = EWM(high, n)
    lma = EWM(low, n)
    cma = EWM(close, n)
    tp = (hma + lma + cma) / 3
    ma = EWM(tp, n)
    md = EWM(|tp - ma|, n)
    factor = (tp - ma) / md

    实现说明:
    使用三重EWM平滑后计算修正的CCI指标
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'hma': None,
                'lma': None,
                'cma': None,
                'tp': None,
                'ma': None,
                'md': None
            }

        state = self._states[symbol]

        # EWM平滑
        state['hma'] = high if state['hma'] is None else self.alpha * high + (1 - self.alpha) * state['hma']
        state['lma'] = low if state['lma'] is None else self.alpha * low + (1 - self.alpha) * state['lma']
        state['cma'] = close if state['cma'] is None else self.alpha * close + (1 - self.alpha) * state['cma']

        # 计算典型价格
        tp = (state['hma'] + state['lma'] + state['cma']) / 3
        state['tp'] = tp

        # EWM平滑tp
        state['ma'] = tp if state['ma'] is None else self.alpha * tp + (1 - self.alpha) * state['ma']

        # 计算平均偏差
        abs_diff = abs(tp - state['ma'])
        state['md'] = abs_diff if state['md'] is None else self.alpha * abs_diff + (1 - self.alpha) * state['md']

        # 避免除零
        if state['md'] == 0 or state['md'] is None:
            return None

        # 计算最终因子
        factor = (tp - state['ma']) / state['md']

        return factor

    def reset(self):
        """重置状态"""
        self._states.clear()
