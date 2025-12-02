#!/usr/bin/env python3
"""EMA组支撑阻力 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class EmaGroupSrFactor(BaseFactor):
    """EMA组支撑阻力

    原理: 使用多条EMA构成支撑阻力带
    - 短期组: EMA(5,8,13)
    - 中期组: EMA(21,34,55)
    - 价格在所有EMA上方: 强多头
    - 价格在所有EMA下方: 强空头
    - EMA组收敛/发散反映趋势强度
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.ema_periods = params.get('ema_periods', [5, 8, 13, 21, 34, 55])
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return max(self.ema_periods) + 10

    def _calculate_ema(self, value: float, prev_ema: Optional[float], period: int) -> float:
        """计算EMA"""
        alpha = 2.0 / (period + 1.0)
        if prev_ema is None:
            return value
        return alpha * value + (1 - alpha) * prev_ema

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            ema_state = {f'ema_{p}': None for p in self.ema_periods}
            ema_state.update({'count': 0})
            self._factor_states[symbol] = ema_state

        state = self._factor_states[symbol]
        state['count'] += 1

        # 更新所有EMA
        for period in self.ema_periods:
            state[f'ema_{period}'] = self._calculate_ema(
                market_data.close, state[f'ema_{period}'], period
            )

        if state['count'] < max(self.ema_periods):
            return None

        # 获取所有EMA值
        ema_values = [state[f'ema_{p}'] for p in self.ema_periods]
        current_price = market_data.close

        # 1. 价格相对于EMA组的位置
        above_count = sum(1 for ema in ema_values if current_price > ema)
        position_ratio = (above_count / len(ema_values)) * 2 - 1  # [-1, 1]

        # 2. EMA排列顺序 (是否呈现多头/空头排列)
        sorted_emas = sorted(ema_values)
        is_bull_aligned = (ema_values == sorted_emas)  # 从小到大排列=多头
        is_bear_aligned = (ema_values == sorted_emas[::-1])  # 从大到小=空头

        alignment_signal = 0.0
        if is_bull_aligned:
            alignment_signal = 0.5
        elif is_bear_aligned:
            alignment_signal = -0.5

        # 3. EMA组的发散/收敛程度
        ema_range = (max(ema_values) - min(ema_values)) / max(ema_values) if max(ema_values) > 0 else 0
        # 发散度越大，趋势越强
        divergence_strength = np.tanh(ema_range * 20)

        # 4. 价格距离最近EMA的距离
        nearest_ema = min(ema_values, key=lambda x: abs(x - current_price))
        distance_signal = (current_price - nearest_ema) / nearest_ema if nearest_ema > 0 else 0

        # 综合信号
        signal = (
            position_ratio * 0.35 +
            alignment_signal * 0.30 +
            np.tanh(distance_signal * 15) * 0.20 +
            divergence_strength * position_ratio / abs(position_ratio) * 0.15 if position_ratio != 0 else 0
        )

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.6:
            return f"价格在EMA组上方(强支撑): {value:.4f}"
        elif value > 0:
            return f"EMA支撑: {value:.4f}"
        elif value < -0.6:
            return f"价格在EMA组下方(强阻力): {value:.4f}"
        elif value < 0:
            return f"EMA阻力: {value:.4f}"
        return f"在EMA组内: {value:.4f}"

    def __str__(self) -> str:
        return f"EmaGroupSrFactor(Ema_Group_Sr)"
