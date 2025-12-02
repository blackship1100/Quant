#!/usr/bin/env python3
"""十指共振 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class TenFingerResonanceFactor(BaseFactor):
    """十指共振 - 10条EMA对齐共振

    原理: 使用10条不同周期的EMA
    - 周期: 5, 8, 10, 12, 15, 18, 20, 25, 30, 35
    - 共振: 所有EMA按顺序排列(多头/空头)
    - 价格位置: 相对于EMA组的位置
    - EMA聚拢: 趋势即将形成; EMA发散: 趋势强劲
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.ema_periods = params.get('ema_periods', [5, 8, 10, 12, 15, 18, 20, 25, 30, 35])
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return max(self.ema_periods) + 10

    def _calculate_ema(self, value: float, prev_ema: Optional[float], period: int) -> float:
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

        # 1. 检测共振 (EMA完美排列)
        # 多头排列: EMA(5) > EMA(8) > ... > EMA(35)
        # 空头排列: EMA(5) < EMA(8) < ... < EMA(35)
        sorted_desc = sorted(ema_values, reverse=True)
        sorted_asc = sorted(ema_values)

        is_bull_resonance = (ema_values == sorted_desc)  # 多头共振
        is_bear_resonance = (ema_values == sorted_asc)   # 空头共振

        # 部分共振: 至少7条EMA按序排列
        partial_bull = 0
        partial_bear = 0
        for i in range(len(ema_values) - 1):
            if ema_values[i] > ema_values[i+1]:
                partial_bull += 1
            if ema_values[i] < ema_values[i+1]:
                partial_bear += 1

        resonance_signal = 0.0
        if is_bull_resonance:
            resonance_signal = 0.7  # 完美多头共振
        elif is_bear_resonance:
            resonance_signal = -0.7  # 完美空头共振
        elif partial_bull >= 7:
            resonance_signal = 0.4  # 部分多头共振
        elif partial_bear >= 7:
            resonance_signal = -0.4  # 部分空头共振

        # 2. 价格相对EMA组的位置
        above_count = sum(1 for ema in ema_values if current_price > ema)
        position_ratio = (above_count / len(ema_values)) * 2 - 1  # [-1, 1]

        # 3. EMA聚散度
        ema_range = (max(ema_values) - min(ema_values)) / max(ema_values) if max(ema_values) > 0 else 0
        # 聚拢(小值): 可能突破; 发散(大值): 趋势强劲
        convergence_state = 1 - min(ema_range * 50, 1)  # [0,1], 1=聚拢

        # 4. 价格与最快EMA的距离
        fastest_ema = state[f'ema_{min(self.ema_periods)}']
        price_deviation = (current_price - fastest_ema) / fastest_ema if fastest_ema > 0 else 0

        # 综合信号
        # 共振时信号最强，位置和偏离度提供辅助
        signal = (
            resonance_signal * 0.45 +
            position_ratio * 0.25 +
            np.tanh(price_deviation * 15) * 0.20 +
            convergence_state * position_ratio / abs(position_ratio) * 0.10 if position_ratio != 0 else 0
        )

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.6:
            return f"十指共振多头(EMA完美排列): {value:.4f}"
        elif value > 0.3:
            return f"多头趋势: {value:.4f}"
        elif value > 0:
            return f"偏多: {value:.4f}"
        elif value < -0.6:
            return f"十指共振空头(EMA完美排列): {value:.4f}"
        elif value < -0.3:
            return f"空头趋势: {value:.4f}"
        elif value < 0:
            return f"偏空: {value:.4f}"
        return f"震荡(无共振): {value:.4f}"

    def __str__(self) -> str:
        return f"TenFingerResonanceFactor(Ten_Finger_Resonance)"
