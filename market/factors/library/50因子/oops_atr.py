#!/usr/bin/env python3
"""OOPS ATR - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class OopsAtrFactor(BaseFactor):
    """OOPS Pattern + ATR

    原理: OOPS(Opening Price Reversal)形态
    - OOPS买入: 开盘价低于前一日低点，但收盘价高于前一日高点
    - OOPS卖出: 开盘价高于前一日高点，但收盘价低于前一日低点
    - 使用ATR衡量突破的有效性
    - 这是一个反转形态指标
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.atr_period = params.get('atr_period', 14)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.atr_period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'prev_high': None,
                'prev_low': None,
                'prev_close': None,
                'prev_open': None,
                'atr': None,
                'oops_signal': 0.0,
                'signal_decay': 0,
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        current_open = market_data.open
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

            alpha = 1.0 / self.atr_period
            if state['atr'] is None:
                state['atr'] = tr
            else:
                state['atr'] = alpha * tr + (1 - alpha) * state['atr']

        # 检测OOPS形态
        if (state['prev_high'] is not None and state['prev_low'] is not None and
            state['atr'] is not None and state['count'] > self.atr_period):

            # OOPS买入形态
            # 开盘价低于前一日低点，收盘价高于前一日高点
            if current_open < state['prev_low'] and current_close > state['prev_high']:
                # 计算突破强度 (相对于ATR)
                breakthrough_strength = (current_close - state['prev_high']) / state['atr'] if state['atr'] > 0 else 0
                state['oops_signal'] = min(0.9, 0.5 + breakthrough_strength * 0.2)
                state['signal_decay'] = 15  # 信号持续15个周期

            # OOPS卖出形态
            # 开盘价高于前一日高点，收盘价低于前一日低点
            elif current_open > state['prev_high'] and current_close < state['prev_low']:
                breakthrough_strength = (state['prev_low'] - current_close) / state['atr'] if state['atr'] > 0 else 0
                state['oops_signal'] = max(-0.9, -0.5 - breakthrough_strength * 0.2)
                state['signal_decay'] = 15

        # 信号衰减
        if state['signal_decay'] > 0:
            state['signal_decay'] -= 1
            decay_factor = state['signal_decay'] / 15.0
            signal = state['oops_signal'] * decay_factor
        else:
            # 没有OOPS信号时，使用ATR相对位置
            if state['prev_high'] is not None and state['prev_low'] is not None and state['atr'] is not None:
                # 价格相对于前一日区间的位置
                prev_range = state['prev_high'] - state['prev_low']
                if prev_range > 0:
                    position = (current_close - state['prev_low']) / prev_range
                    # 归一化到[-1, 1]
                    signal = (position - 0.5) * 2
                    # 根据ATR调整信号强度
                    atr_factor = min(state['atr'] / current_close, 0.1) if current_close > 0 else 0
                    signal = signal * (1 - atr_factor * 5)  # 波动大时减弱信号
                else:
                    signal = 0.0
            else:
                signal = 0.0

        # 更新前一日数据
        state['prev_high'] = current_high
        state['prev_low'] = current_low
        state['prev_close'] = current_close
        state['prev_open'] = current_open

        if state['count'] < 2:
            return None

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.6:
            return f"OOPS买入形态: {value:.4f}"
        elif value > 0:
            return f"偏多: {value:.4f}"
        elif value < -0.6:
            return f"OOPS卖出形态: {value:.4f}"
        elif value < 0:
            return f"偏空: {value:.4f}"
        return f"无OOPS形态: {value:.4f}"

    def __str__(self) -> str:
        return f"OopsAtrFactor(Oops_Atr)"
