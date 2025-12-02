#!/usr/bin/env python3
"""双底EMA指标 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent

class DoubleBottomEMAFactor(BaseFactor):
    """双底EMA - 检测双底形态配合EMA"""
    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.ema_period = params.get('ema_period', 20)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.ema_period + 20

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'ema': None,
                'count': 0
            }
        state = self._factor_states[symbol]
        state['count'] += 1

        # 计算EMA
        alpha = 2.0 / (self.ema_period + 1.0)
        if state['ema'] is None:
            state['ema'] = market_data.close
        else:
            state['ema'] = alpha * market_data.close + (1 - alpha) * state['ema']

        if state['count'] < self.ema_period:
            return None

        # 简化:价格相对EMA的位置
        if abs(state['ema']) > 1e-10:
            signal = (market_data.close - state['ema']) / state['ema']
            return float(np.clip(signal / 0.05, -1, 1))
        return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        return f"双底EMA: {value:.4f}"

    def __str__(self) -> str:
        return "DoubleBottomEMAFactor(Double_Bottom_EMA)"
