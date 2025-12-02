#!/usr/bin/env python3
"""Chandelier止损 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ChandelierExitFactor(BaseFactor):
    """Chandelier Exit止损指标

    原理: 基于ATR的动态止损线
    - Long Stop = Highest(period) - ATR(period) * multiplier
    - Short Stop = Lowest(period) + ATR(period) * multiplier
    - 价格在Long Stop上方为多头，在Short Stop下方为空头
    - 这是一个趋势跟踪止损指标
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.period = params.get('period', 22)
        self.atr_multiplier = params.get('atr_multiplier', 3.0)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'high_history': deque(maxlen=self.period),
                'low_history': deque(maxlen=self.period),
                'close_history': deque(maxlen=self.period),
                'prev_close': None,
                'atr': None,
                'long_stop': None,
                'short_stop': None,
                'trend': 0,  # 1=多头, -1=空头
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        current_high = market_data.high
        current_low = market_data.low
        current_close = market_data.close

        state['high_history'].append(current_high)
        state['low_history'].append(current_low)
        state['close_history'].append(current_close)

        # 计算ATR (使用RMA平滑)
        if state['prev_close'] is not None:
            tr = max(
                current_high - current_low,
                abs(current_high - state['prev_close']),
                abs(current_low - state['prev_close'])
            )

            # RMA (Wilder's smoothing)
            alpha = 1.0 / self.period
            if state['atr'] is None:
                state['atr'] = tr
            else:
                state['atr'] = alpha * tr + (1 - alpha) * state['atr']

        state['prev_close'] = current_close

        if state['count'] < self.period:
            return None

        # 计算Highest和Lowest
        highest = max(state['high_history'])
        lowest = min(state['low_history'])

        # 计算Chandelier Exit止损线
        if state['atr'] is not None:
            long_stop = highest - state['atr'] * self.atr_multiplier
            short_stop = lowest + state['atr'] * self.atr_multiplier

            # 更新趋势方向
            prev_trend = state['trend']

            if current_close > short_stop:
                state['trend'] = 1  # 多头
            elif current_close < long_stop:
                state['trend'] = -1  # 空头
            # 否则保持之前的趋势

            state['long_stop'] = long_stop
            state['short_stop'] = short_stop

            # 计算信号
            # 1. 趋势方向
            trend_signal = state['trend']

            # 2. 价格相对止损线的距离
            if state['trend'] == 1:
                # 多头: 价格距离long_stop越远越强
                distance = (current_close - long_stop) / long_stop if long_stop > 0 else 0
                strength = np.tanh(distance * 20)
            else:
                # 空头: 价格距离short_stop越远越强
                distance = (short_stop - current_close) / short_stop if short_stop > 0 else 0
                strength = np.tanh(distance * 20)

            # 3. 趋势切换信号
            switch_boost = 0.0
            if prev_trend != state['trend'] and prev_trend != 0:
                switch_boost = 0.3 * state['trend']  # 趋势切换时增强信号

            signal = trend_signal * 0.6 + strength * 0.3 + switch_boost

            return float(np.clip(signal, -1, 1))

        return None

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"强多头趋势(价格远离止损): {value:.4f}"
        elif value > 0:
            return f"多头趋势: {value:.4f}"
        elif value < -0.5:
            return f"强空头趋势(价格远离止损): {value:.4f}"
        elif value < 0:
            return f"空头趋势: {value:.4f}"
        return f"趋势不明: {value:.4f}"

    def __str__(self) -> str:
        return f"ChandelierExitFactor(Chandelier_Exit)"
