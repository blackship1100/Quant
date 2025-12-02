#!/usr/bin/env python3
"""
TMF因子 - Twiggs Money Flow
用价格对成交量加权，使用真实最低价和真实最高价
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class TmfFactor(BaseFactor):
    """TMF因子"""

    def __init__(self, name: str, period: int = 80, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算TMF因子

        公式:
        HIGH_TRUE=MAX(HIGH,REF(CLOSE,1))
        LOW_TRUE=MIN(LOW,REF(CLOSE,1))
        TMF=EMA(VOL*(2*CLOSE-HIGH_TRUE-LOW_TRUE)/(HIGH_TRUE-LOW_TRUE),N)/EMA(VOL,N)
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'ema_weighted_vol': None,
                'ema_vol': None
            }

        state = self._states[symbol]
        close = market_data.close
        high = market_data.high
        low = market_data.low
        volume = market_data.volume

        if state['prev_close'] is None:
            state['prev_close'] = close
            state['ema_weighted_vol'] = 0.0
            state['ema_vol'] = volume
            return None

        # 计算真实高低价
        high_true = max(high, state['prev_close'])
        low_true = min(low, state['prev_close'])

        # 计算加权成交量
        if high_true > low_true:
            weighted_vol = volume * (2 * close - high_true - low_true) / (high_true - low_true)
        else:
            weighted_vol = 0.0

        # EMA计算
        if state['ema_weighted_vol'] is None:
            state['ema_weighted_vol'] = weighted_vol
        else:
            state['ema_weighted_vol'] = self.alpha * weighted_vol + (1 - self.alpha) * state['ema_weighted_vol']

        state['ema_vol'] = self.alpha * volume + (1 - self.alpha) * state['ema_vol']

        # 更新前一个收盘价
        state['prev_close'] = close

        # 计算TMF
        if state['ema_vol'] > 1e-9:
            return state['ema_weighted_vol'] / state['ema_vol']
        return None

    def reset(self):
        """重置状态"""
        self._states.clear()
