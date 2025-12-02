#!/usr/bin/env python3
"""乖离率三线版 - 原始Pine Script指标转换"""

import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class BiasTripleFactor(BaseFactor):
    """乖离率三线版

    原理: 计算价格相对于三条EMA的乖离率
          fast = (close - ema21) / ema21 * 100
          medium = (close - ema55) / ema55 * 100
          slow = (close - ema144) / ema144 * 100
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.fast_length = params.get('fast_length', 21)
        self.medium_length = params.get('medium_length', 55)
        self.slow_length = params.get('slow_length', 144)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.slow_length + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        current_close = market_data.close

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'fast_ema': None,
                'medium_ema': None,
                'slow_ema': None,
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 计算三条EMA
        alpha_fast = 2.0 / (self.fast_length + 1.0)
        alpha_medium = 2.0 / (self.medium_length + 1.0)
        alpha_slow = 2.0 / (self.slow_length + 1.0)

        if state['fast_ema'] is None:
            state['fast_ema'] = current_close
            state['medium_ema'] = current_close
            state['slow_ema'] = current_close
        else:
            state['fast_ema'] = alpha_fast * current_close + (1 - alpha_fast) * state['fast_ema']
            state['medium_ema'] = alpha_medium * current_close + (1 - alpha_medium) * state['medium_ema']
            state['slow_ema'] = alpha_slow * current_close + (1 - alpha_slow) * state['slow_ema']

        if state['count'] < self.slow_length:
            return None

        # 计算乖离率
        # 返回slow乖离率(Pine Script主要plot的是slow)
        if abs(state['slow_ema']) > 1e-10:
            bias_slow = (current_close - state['slow_ema']) / state['slow_ema'] * 100
            # 归一化到[-1, 1]: 乖离率一般在-20%到+20%范围内
            return float(np.clip(bias_slow / 20.0, -1, 1))

        return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        bias_pct = value * 20  # 转回百分比
        return f"乖离率: {bias_pct:.2f}%"

    def __str__(self) -> str:
        return f"BiasTripleFactor(Bias_Triple)"
