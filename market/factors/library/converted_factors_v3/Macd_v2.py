#!/usr/bin/env python3
"""
Macd_v2因子 - MACD变种版本

原始实现逻辑：
使用high和low的平均价格(而非close)计算MACD
HL_AVG = 0.5 * HIGH + 0.5 * LOW
EMA1 = EMA(HL_AVG, n)
EMA2 = EMA(HL_AVG, 2*n)
DIF = EMA1 - EMA2
DEA = EMA(DIF, n/2)
MACD_v2 = 10 * (2 * DIF - DEA)
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class Macd_v2Factor(BaseFactor):
    """
    Macd_v2因子 - 基于高低价的MACD变种

    原理：
    与传统MACD不同，使用(HIGH+LOW)/2代替CLOSE来计算MACD
    HL_AVG = (HIGH + LOW) / 2
    EMA_SHORT = EMA(HL_AVG, N)
    EMA_LONG = EMA(HL_AVG, 2*N)
    DIF = EMA_SHORT - EMA_LONG
    DEA = EMA(DIF, N/2)
    MACD_v2 = 10 * (2 * DIF - DEA)

    因子特征：
    - 使用高低价平均，更能反映整体价格趋势
    - 相比收盘价MACD，对盘中波动更敏感
    - 正值：上升趋势，负值：下降趋势

    实现细节：
    - 使用EWM增量计算
    - span参数转换为alpha: alpha = 2/(span+1)
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.short_period = period
        self.long_period = 2 * period
        self.signal_period = max(int(period / 2), 1)

        self.alpha_short = 2.0 / (self.short_period + 1)
        self.alpha_long = 2.0 / (self.long_period + 1)
        self.alpha_signal = 2.0 / (self.signal_period + 1)

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Macd_v2增量计算"""
        current_high = market_data.high
        current_low = market_data.low
        hl_avg = (current_high + current_low) / 2.0

        if symbol not in self._states:
            self._states[symbol] = {
                'ema_short': None,
                'ema_long': None,
                'dea': None,
                'count': 0
            }
            return None

        state = self._states[symbol]

        if state['ema_short'] is None:
            state['ema_short'] = hl_avg
        else:
            state['ema_short'] = self.alpha_short * hl_avg + (1 - self.alpha_short) * state['ema_short']

        if state['ema_long'] is None:
            state['ema_long'] = hl_avg
        else:
            state['ema_long'] = self.alpha_long * hl_avg + (1 - self.alpha_long) * state['ema_long']

        state['count'] += 1
        if state['count'] < self.long_period:
            return None

        dif = state['ema_short'] - state['ema_long']

        if state['dea'] is None:
            state['dea'] = dif
        else:
            state['dea'] = self.alpha_signal * dif + (1 - self.alpha_signal) * state['dea']

        if state['count'] < self.long_period + self.signal_period:
            return None

        macd = 10.0 * (2.0 * dif - state['dea'])
        return float(macd)

    def reset(self):
        self._states.clear()
