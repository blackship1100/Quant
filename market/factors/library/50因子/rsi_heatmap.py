#!/usr/bin/env python3
"""RSI热力图 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class RsiHeatmapFactor(BaseFactor):
    """RSI热力图 - 多周期RSI组合

    原理: 使用多个不同周期的RSI构建热力图
    - 快速RSI(7): 短期超买超卖
    - 中速RSI(14): 标准RSI
    - 慢速RSI(21): 长期趋势
    - 所有RSI>70: 强超买; 所有RSI<30: 强超卖
    - RSI组合判断趋势一致性
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.rsi_periods = params.get('rsi_periods', [7, 14, 21])
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return max(self.rsi_periods) + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            rsi_states = {}
            for period in self.rsi_periods:
                rsi_states[f'rsi_{period}_avg_gain'] = 0.0
                rsi_states[f'rsi_{period}_avg_loss'] = 0.0
                rsi_states[f'rsi_{period}_value'] = 50.0

            rsi_states.update({
                'prev_close': None,
                'count': 0
            })
            self._factor_states[symbol] = rsi_states

        state = self._factor_states[symbol]
        state['count'] += 1
        current_close = market_data.close

        # 计算每个周期的RSI
        rsi_values = []
        for period in self.rsi_periods:
            if state['prev_close'] is not None:
                change = current_close - state['prev_close']
                gain = max(change, 0)
                loss = max(-change, 0)

                alpha = 1.0 / period
                gain_key = f'rsi_{period}_avg_gain'
                loss_key = f'rsi_{period}_avg_loss'

                if state['count'] <= period:
                    state[gain_key] += gain
                    state[loss_key] += loss
                    if state['count'] == period:
                        state[gain_key] /= period
                        state[loss_key] /= period
                else:
                    state[gain_key] = alpha * gain + (1 - alpha) * state[gain_key]
                    state[loss_key] = alpha * loss + (1 - alpha) * state[loss_key]

                # 计算RSI
                if state[loss_key] > 1e-10:
                    rs = state[gain_key] / state[loss_key]
                    rsi = 100.0 - 100.0 / (1.0 + rs)
                else:
                    rsi = 100.0

                state[f'rsi_{period}_value'] = rsi
                rsi_values.append(rsi)
            else:
                rsi_values.append(50.0)

        state['prev_close'] = current_close

        if state['count'] < max(self.rsi_periods):
            return None

        # 分析RSI组合
        # 1. 平均RSI
        avg_rsi = sum(rsi_values) / len(rsi_values)
        avg_signal = (avg_rsi - 50.0) / 50.0

        # 2. RSI一致性 (所有RSI方向一致时信号更强)
        above_50 = sum(1 for rsi in rsi_values if rsi > 50)
        consistency = abs(above_50 / len(rsi_values) * 2 - 1)  # [0, 1]

        # 3. 极端区域检测
        extreme_signal = 0.0
        overbought_count = sum(1 for rsi in rsi_values if rsi > 70)
        oversold_count = sum(1 for rsi in rsi_values if rsi < 30)

        if overbought_count == len(rsi_values):
            extreme_signal = -0.3  # 全部超买，看跌
        elif oversold_count == len(rsi_values):
            extreme_signal = 0.3  # 全部超卖，看涨
        elif overbought_count >= len(rsi_values) / 2:
            extreme_signal = -0.15
        elif oversold_count >= len(rsi_values) / 2:
            extreme_signal = 0.15

        # 4. RSI发散度 (不同周期RSI的差异)
        rsi_range = max(rsi_values) - min(rsi_values)
        divergence_factor = min(rsi_range / 20.0, 0.3)  # RSI差异大时降低信号强度

        # 综合信号
        signal = (
            avg_signal * consistency * 0.5 +
            extreme_signal * 0.3 +
            avg_signal * (1 - divergence_factor) * 0.2
        )

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.6:
            return f"多周期RSI超卖(看涨): {value:.4f}"
        elif value > 0:
            return f"RSI偏多: {value:.4f}"
        elif value < -0.6:
            return f"多周期RSI超买(看跌): {value:.4f}"
        elif value < 0:
            return f"RSI偏空: {value:.4f}"
        return f"RSI中性: {value:.4f}"

    def __str__(self) -> str:
        return f"RsiHeatmapFactor(Rsi_Heatmap)"
