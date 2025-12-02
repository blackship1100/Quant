#!/usr/bin/env python3
"""
TrTrix因子 - EMA变化率
单次EMA的变化率
"""

from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class TrTrixFactor(BaseFactor):
    """TrTrix因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算TrTrix因子

        公式:
        tr_trix = EMA(CLOSE, N)
        TrTrix = pct_change(tr_trix)
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'ema': None,
                'prev_ema': None
            }

        state = self._states[symbol]
        close = market_data.close

        # 计算EMA
        if state['ema'] is None:
            state['ema'] = close
            state['prev_ema'] = close
            return None

        # 保存前一个EMA
        state['prev_ema'] = state['ema']

        # 更新EMA
        state['ema'] = self.alpha * close + (1 - self.alpha) * state['ema']

        # 计算变化率
        if state['prev_ema'] is not None and state['prev_ema'] > 1e-9:
            return (state['ema'] - state['prev_ema']) / state['prev_ema']

        return None

    def reset(self):
        """重置状态"""
        self._states.clear()
