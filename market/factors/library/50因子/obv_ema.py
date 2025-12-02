#!/usr/bin/env python3
"""OBV均线版 - 原始Pine Script指标转换"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class OBVEMAFactor(BaseFactor):
    """OBV EMA - 能量潮指标的EMA平滑版本

    原理: OBV = cum(sign(change(close)) * volume)
         然后对OBV做EMA平滑,比较OBV与其EMA
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.period = params.get('period', 14)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        current_close = market_data.close
        current_volume = market_data.volume

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'prev_close': None,
                'obv': 0.0,
                'obv_ema': None,
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 计算OBV
        if state['prev_close'] is not None:
            if current_close > state['prev_close']:
                state['obv'] += current_volume
            elif current_close < state['prev_close']:
                state['obv'] -= current_volume

        state['prev_close'] = current_close

        # 计算OBV的EMA
        alpha = 2.0 / (self.period + 1.0)
        if state['obv_ema'] is None:
            state['obv_ema'] = state['obv']
        else:
            state['obv_ema'] = alpha * state['obv'] + (1 - alpha) * state['obv_ema']

        if state['count'] < self.period:
            return None

        # 归一化: OBV相对于其EMA的偏离度
        if abs(state['obv_ema']) > 1e-10:
            signal = (state['obv'] - state['obv_ema']) / abs(state['obv_ema'])
            return float(np.clip(signal, -1, 1))

        return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        return f"OBV偏离EMA: {value:.4f}"

    def __str__(self) -> str:
        return f"OBVEMAFactor(OBV_EMA)"
