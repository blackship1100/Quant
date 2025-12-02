#!/usr/bin/env python3
"""振荡器指标 - 原始Pine Script指标转换(简化版)"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class OscillatorIndicatorFactor(BaseFactor):
    """振荡器指标 (基于Ichimoku简化版)

    原理:
    1. 计算Donchian通道中线(转换线和基准线)
    2. 计算Kumo云图(领先跨度A和B)
    3. signal = price - kumo_center (价格相对于云图中心的位置)
    4. 归一化到[-1, 1]

    这是原始Pine Script复杂振荡器的简化版本,保留核心逻辑
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.conversion_periods = params.get('conversion_periods', 9)    # 转换线周期
        self.base_periods = params.get('base_periods', 26)               # 基准线周期
        self.lagging_span_periods = params.get('lagging_span_periods', 52)  # 领先跨度B周期

        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return max(self.base_periods, self.lagging_span_periods) + 10

    def _donchian(self, history: deque, period: int) -> float:
        """计算Donchian中线: (highest + lowest) / 2"""
        if len(history) < period:
            return 0.0
        window = list(history)[-period:]
        return (max(window) + min(window)) / 2.0

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        if symbol not in self._factor_states:
            max_period = max(self.conversion_periods, self.base_periods, self.lagging_span_periods)
            self._factor_states[symbol] = {
                'high_history': deque(maxlen=max_period + 10),
                'low_history': deque(maxlen=max_period + 10),
                'close_history': deque(maxlen=max_period + 10),
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 保存历史
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)
        state['close_history'].append(current_close)

        # 需要足够数据
        if state['count'] < max(self.base_periods, self.lagging_span_periods):
            return None

        # 1. 计算转换线 (Tenkan-sen): Donchian(9)
        conversion_high = self._donchian(state['high_history'], self.conversion_periods)
        conversion_low = self._donchian(state['low_history'], self.conversion_periods)
        conversion = (conversion_high + conversion_low) / 2.0

        # 2. 计算基准线 (Kijun-sen): Donchian(26)
        base_high = self._donchian(state['high_history'], self.base_periods)
        base_low = self._donchian(state['low_history'], self.base_periods)
        base = (base_high + base_low) / 2.0

        # 3. 计算领先跨度A (Senkou Span A): (conversion + base) / 2
        kumo_a = (conversion + base) / 2.0

        # 4. 计算领先跨度B (Senkou Span B): Donchian(52)
        lagging_high = self._donchian(state['high_history'], self.lagging_span_periods)
        lagging_low = self._donchian(state['low_history'], self.lagging_span_periods)
        kumo_b = (lagging_high + lagging_low) / 2.0

        # 5. 计算云图中心
        kumo_center = (kumo_a + kumo_b) / 2.0

        # 6. 信号: 价格相对于云图中心的位置
        if abs(kumo_center) > 1e-10:
            signal = (current_close - kumo_center) / kumo_center
        else:
            signal = 0.0

        # 7. 附加因子: 转换线与基准线的关系
        if abs(base) > 1e-10:
            conversion_base_signal = (conversion - base) / base * 0.5
        else:
            conversion_base_signal = 0.0

        # 8. 综合信号
        combined_signal = signal * 0.7 + conversion_base_signal * 0.3

        # 归一化: 假设±10%为极限
        return float(np.clip(combined_signal / 0.1, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"强多头(价格远超云图): {value:.4f}"
        elif value > 0:
            return f"多头(价格在云图上方): {value:.4f}"
        elif value < -0.5:
            return f"强空头(价格远低于云图): {value:.4f}"
        elif value < 0:
            return f"空头(价格在云图下方): {value:.4f}"
        return f"中性(价格接近云图): {value:.4f}"

    def __str__(self) -> str:
        return f"OscillatorIndicatorFactor(Oscillator)"
