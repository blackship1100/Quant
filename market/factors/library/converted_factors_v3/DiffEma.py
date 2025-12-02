#!/usr/bin/env python3
"""
DiffEma因子 - EMA差值比率
短期和长期EMA差值相对均值的偏离
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class DiffEmaFactor(BaseFactor):
    """DiffEma因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period_long = 3 * period
        self.alpha_short = 2.0 / (period + 1)
        self.alpha_long = 2.0 / (self.period_long + 1)
        self.alpha_mean = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算DiffEma因子

        公式:
        EMA_SHORT = EMA(CLOSE, N)
        EMA_LONG = EMA(CLOSE, 3*N)
        DIFF_EMA = EMA_SHORT - EMA_LONG
        DIFF_EMA_MEAN = EMA(DIFF_EMA, N)
        DiffEma = DIFF_EMA / DIFF_EMA_MEAN - 1
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'ema_short': None,
                'ema_long': None,
                'diff_ema_mean': None
            }

        state = self._states[symbol]
        close = market_data.close

        # 初始化EMA
        if state['ema_short'] is None:
            state['ema_short'] = close
            state['ema_long'] = close
            state['diff_ema_mean'] = 0.0
            return None

        # 更新短期和长期EMA
        state['ema_short'] = self.alpha_short * close + (1 - self.alpha_short) * state['ema_short']
        state['ema_long'] = self.alpha_long * close + (1 - self.alpha_long) * state['ema_long']

        # 计算DIFF_EMA
        diff_ema = state['ema_short'] - state['ema_long']

        # 更新DIFF_EMA_MEAN
        if state['diff_ema_mean'] is None:
            state['diff_ema_mean'] = diff_ema
        else:
            state['diff_ema_mean'] = self.alpha_mean * diff_ema + (1 - self.alpha_mean) * state['diff_ema_mean']

        # 计算因子值
        if abs(state['diff_ema_mean']) > 1e-9:
            return diff_ema / state['diff_ema_mean'] - 1.0

        return None

    def reset(self):
        """重置状态"""
        self._states.clear()
