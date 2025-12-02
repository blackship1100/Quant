#!/usr/bin/env python3
"""归一化超级趋势 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class NormalizedSupertrendFactor(BaseFactor):
    """归一化Supertrend指标

    原理:
    - Basic Upper Band = (High + Low) / 2 + Multiplier * ATR
    - Basic Lower Band = (High + Low) / 2 - Multiplier * ATR
    - Supertrend跟踪趋势方向
    - 价格>Supertrend: 多头; 价格<Supertrend: 空头
    - 归一化: 计算价格距离Supertrend的相对距离
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.period = params.get('period', 10)
        self.multiplier = params.get('multiplier', 3.0)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'prev_close': None,
                'atr': None,
                'supertrend': None,
                'trend': 1,  # 1=多头, -1=空头
                'final_ub': None,  # Final Upper Band
                'final_lb': None,  # Final Lower Band
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        # 计算ATR (使用RMA平滑)
        if state['prev_close'] is not None:
            tr = max(
                current_high - current_low,
                abs(current_high - state['prev_close']),
                abs(current_low - state['prev_close'])
            )

            alpha = 1.0 / self.period
            if state['atr'] is None:
                state['atr'] = tr
            else:
                state['atr'] = alpha * tr + (1 - alpha) * state['atr']

        state['prev_close'] = current_close

        if state['count'] < self.period:
            return None

        # 计算基础上下轨
        hl_avg = (current_high + current_low) / 2.0
        basic_ub = hl_avg + self.multiplier * state['atr']
        basic_lb = hl_avg - self.multiplier * state['atr']

        # 计算最终上下轨
        if state['final_ub'] is None:
            final_ub = basic_ub
        else:
            final_ub = basic_ub if basic_ub < state['final_ub'] or state['prev_close'] > state['final_ub'] else state['final_ub']

        if state['final_lb'] is None:
            final_lb = basic_lb
        else:
            final_lb = basic_lb if basic_lb > state['final_lb'] or state['prev_close'] < state['final_lb'] else state['final_lb']

        state['final_ub'] = final_ub
        state['final_lb'] = final_lb

        # 确定Supertrend方向
        if state['supertrend'] is None:
            state['supertrend'] = final_ub
            state['trend'] = -1

        if state['trend'] == 1:
            if current_close <= final_lb:
                state['supertrend'] = final_ub
                state['trend'] = -1
            else:
                state['supertrend'] = final_lb
        else:
            if current_close >= final_ub:
                state['supertrend'] = final_lb
                state['trend'] = 1
            else:
                state['supertrend'] = final_ub

        # 归一化信号
        # 1. 趋势方向
        trend_signal = float(state['trend'])

        # 2. 价格距离Supertrend的距离
        if state['supertrend'] > 0:
            distance = (current_close - state['supertrend']) / state['supertrend']
            distance_signal = np.tanh(distance * 20)
        else:
            distance_signal = 0.0

        # 3. ATR宽度 (波动率)
        if hl_avg > 0:
            atr_width = state['atr'] / hl_avg
            volatility_factor = min(atr_width * 10, 0.3)  # 波动越大，信号越弱
        else:
            volatility_factor = 0.0

        # 综合信号
        signal = trend_signal * 0.6 + distance_signal * 0.4 - volatility_factor * trend_signal

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"Supertrend多头(价格在上轨上方): {value:.4f}"
        elif value > 0:
            return f"偏多: {value:.4f}"
        elif value < -0.5:
            return f"Supertrend空头(价格在下轨下方): {value:.4f}"
        elif value < 0:
            return f"偏空: {value:.4f}"
        return f"趋势转换中: {value:.4f}"

    def __str__(self) -> str:
        return f"NormalizedSupertrendFactor(Normalized_Supertrend)"
