#!/usr/bin/env python3
"""
WC因子 - Weighted Close
加权收盘价的短期和长期EMA比值
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class WcFactor(BaseFactor):
    """WC因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period_long = 2 * period
        self.alpha_short = 2.0 / (period + 1)
        self.alpha_long = 2.0 / (self.period_long + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算WC因子

        公式:
        WC = (HIGH + LOW + 2*CLOSE) / 4
        EMA1 = EMA(WC, N1)
        EMA2 = EMA(WC, N2)
        Factor = EMA1 / EMA2 - 1
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'ema_short': None,
                'ema_long': None
            }

        state = self._states[symbol]

        # 计算加权收盘价
        wc = (market_data.high + market_data.low + 2 * market_data.close) / 4.0

        # 初始化EMA
        if state['ema_short'] is None:
            state['ema_short'] = wc
            state['ema_long'] = wc
            return None

        # 更新短期和长期EMA
        state['ema_short'] = self.alpha_short * wc + (1 - self.alpha_short) * state['ema_short']
        state['ema_long'] = self.alpha_long * wc + (1 - self.alpha_long) * state['ema_long']

        # 计算因子值（去量纲）
        if abs(state['ema_long']) > 1e-9:
            return state['ema_short'] / state['ema_long'] - 1.0

        return None

    def reset(self):
        """重置状态"""
        self._states.clear()
