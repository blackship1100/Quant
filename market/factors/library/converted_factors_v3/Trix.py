#!/usr/bin/env python3
"""
Trix因子 - 三重指数平滑平均线
三次EMA的变化率
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class TrixFactor(BaseFactor):
    """Trix因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算Trix因子

        公式:
        EMA1 = EMA(CLOSE, N)
        EMA2 = EMA(EMA1, N)
        EMA3 = EMA(EMA2, N)
        TRIX = (EMA3 - REF(EMA3,1)) / REF(EMA3,1)
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'ema1': None,
                'ema2': None,
                'ema3': None,
                'prev_ema3': None
            }

        state = self._states[symbol]
        close = market_data.close

        # 计算第一层EMA
        if state['ema1'] is None:
            state['ema1'] = close
            state['ema2'] = close
            state['ema3'] = close
            state['prev_ema3'] = close
            return None

        state['ema1'] = self.alpha * close + (1 - self.alpha) * state['ema1']

        # 计算第二层EMA
        state['ema2'] = self.alpha * state['ema1'] + (1 - self.alpha) * state['ema2']

        # 计算第三层EMA
        state['prev_ema3'] = state['ema3']
        state['ema3'] = self.alpha * state['ema2'] + (1 - self.alpha) * state['ema3']

        # 计算变化率
        if state['prev_ema3'] is not None and abs(state['prev_ema3']) > 1e-9:
            return (state['ema3'] - state['prev_ema3']) / state['prev_ema3']

        return None

    def reset(self):
        """重置状态"""
        self._states.clear()
