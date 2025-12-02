#!/usr/bin/env python3
"""
Dema因子 - 双重指数移动平均
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class DemaFactor(BaseFactor):
    """
    Dema因子 - 双重指数移动平均指标

    原始公式:
    N=60
    EMA = EMA(CLOSE, N)
    DEMA = 2*EMA - EMA(EMA, N)
    Result = DEMA / (EMA + eps) - 1

    DEMA 结合了单重 EMA 和双重 EMA，在保证平滑性的同时减少滞后性。

    实现说明:
    - 计算收盘价的EMA
    - 计算EMA的EMA
    - 返回归一化的DEMA指标
    """

    def __init__(self, name: str, period: int = 60, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Dema因子"""
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'ema': None,      # EMA(CLOSE, N)
                'ema_ema': None,  # EMA(EMA, N)
            }
            return None

        state = self._states[symbol]

        # 计算 EMA(CLOSE, N)
        if state['ema'] is None:
            state['ema'] = close
        else:
            state['ema'] = self.alpha * close + (1 - self.alpha) * state['ema']

        # 计算 EMA(EMA, N)
        if state['ema_ema'] is None:
            state['ema_ema'] = state['ema']
            return None
        else:
            state['ema_ema'] = self.alpha * state['ema'] + (1 - self.alpha) * state['ema_ema']

        # DEMA = 2*EMA - EMA(EMA)
        dema = 2 * state['ema'] - state['ema_ema']

        # 归一化: DEMA / EMA - 1
        if abs(state['ema']) < 1e-10:
            return 0.0

        result = dema / (state['ema'] + 1e-10) - 1
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
