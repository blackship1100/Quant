#!/usr/bin/env python3
"""Momentum指标 - 原始Pine Script指标转换"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MomentumIndicatorFactor(BaseFactor):
    """Momentum指标 (动量指标)

    原理:
    momentum = close - close[length]

    衡量当前价格相对于N周期前价格的变化
    - 正值表示上涨动量
    - 负值表示下跌动量
    - 值越大表示动量越强
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.length = params.get('length', 10)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.length + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        current_close = market_data.close

        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'close_history': deque(maxlen=self.length + 1),
                'prev_momentum': None
            }

        state = self._factor_states[symbol]

        # 保存历史价格
        state['close_history'].append(current_close)

        # 需要足够数据
        if len(state['close_history']) <= self.length:
            return None

        # 计算动量: close - close[length]
        past_close = state['close_history'][0]
        momentum = current_close - past_close

        # 归一化到[-1, 1]
        # 使用价格的相对变化
        if abs(past_close) > 1e-10:
            relative_momentum = momentum / past_close
            # 假设±20%为极限动量
            normalized = relative_momentum / 0.2
        else:
            normalized = 0.0

        # 检测动量方向变化（用于增强信号）
        signal = float(np.clip(normalized, -1, 1))

        state['prev_momentum'] = momentum

        return signal

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.3:
            return f"强上涨动量: {value:.4f}"
        elif value > 0:
            return f"上涨动量: {value:.4f}"
        elif value < -0.3:
            return f"强下跌动量: {value:.4f}"
        elif value < 0:
            return f"下跌动量: {value:.4f}"
        return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"MomentumIndicatorFactor(Momentum)"
