#!/usr/bin/env python3
"""
Pvo因子 - Percentage Volume Oscillator (成交量百分比振荡器)
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PvoFactor(BaseFactor):
    """
    Pvo因子

    原始公式:
    emap_1 = EMA(volume, n)
    emap_2 = EMA(volume, n*2)
    Pvo = (emap_1 - emap_2) / emap_2

    实现说明:
    使用双EMA计算成交量振荡器，短期EMA周期为n，长期EMA周期为2n
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha_short = 2.0 / (period + 1)
        self.alpha_long = 2.0 / (2 * period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        volume = market_data.volume

        if volume is None or volume <= 0:
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'ema_short': volume,
                'ema_long': volume
            }
            return None

        state = self._states[symbol]

        # 更新短期EMA (n)
        ema_short = self.alpha_short * volume + (1 - self.alpha_short) * state['ema_short']

        # 更新长期EMA (2n)
        ema_long = self.alpha_long * volume + (1 - self.alpha_long) * state['ema_long']

        # 计算Pvo
        if ema_long == 0:
            return None

        pvo = (ema_short - ema_long) / ema_long

        # 更新状态
        state['ema_short'] = ema_short
        state['ema_long'] = ema_long

        return pvo

    def reset(self):
        """重置状态"""
        self._states.clear()
