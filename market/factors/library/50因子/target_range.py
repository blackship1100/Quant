#!/usr/bin/env python3
"""目标区间指标 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent

class TargetRangeFactor(BaseFactor):
    """目标区间 - 价格在高低范围内的相对位置"""
    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.period = params.get('period', 20)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'high_history': deque(maxlen=self.period),
                'low_history': deque(maxlen=self.period),
                'count': 0
            }
        state = self._factor_states[symbol]
        state['count'] += 1
        state['high_history'].append(market_data.high)
        state['low_history'].append(market_data.low)

        if state['count'] < self.period:
            return None

        highest = max(state['high_history'])
        lowest = min(state['low_history'])

        if highest - lowest < 1e-10:
            return 0.0

        # 当前价格在区间内的位置
        position = (market_data.close - lowest) / (highest - lowest)
        return float(np.clip(position * 2 - 1, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        return f"区间位置: {value:.4f}"

    def __str__(self) -> str:
        return "TargetRangeFactor(Target_Range)"
