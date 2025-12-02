#!/usr/bin/env python3
"""MACD日周对比 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MacdDailyWeeklyFactor(BaseFactor):
    """MACD日周对比

    原理: 标准MACD指标
    - MACD = EMA(12) - EMA(26)
    - Signal = EMA(MACD, 9)
    - Histogram = MACD - Signal
    - 使用柱状图和交叉信号判断趋势
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.fast_period = params.get('fast_period', 12)
        self.slow_period = params.get('slow_period', 26)
        self.signal_period = params.get('signal_period', 9)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.slow_period + self.signal_period + 10

    def _calculate_ema(self, value: float, prev_ema: Optional[float], period: int) -> float:
        alpha = 2.0 / (period + 1.0)
        if prev_ema is None:
            return value
        return alpha * value + (1 - alpha) * prev_ema

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'fast_ema': None,
                'slow_ema': None,
                'signal_ema': None,
                'prev_macd': None,
                'prev_signal': None,
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 计算快慢EMA
        state['fast_ema'] = self._calculate_ema(market_data.close, state['fast_ema'], self.fast_period)
        state['slow_ema'] = self._calculate_ema(market_data.close, state['slow_ema'], self.slow_period)

        if state['count'] < self.slow_period:
            return None

        # 计算MACD
        macd = state['fast_ema'] - state['slow_ema']

        # 计算信号线
        state['signal_ema'] = self._calculate_ema(macd, state['signal_ema'], self.signal_period)

        if state['count'] < self.slow_period + self.signal_period:
            state['prev_macd'] = macd
            state['prev_signal'] = state['signal_ema']
            return None

        # 计算柱状图
        histogram = macd - state['signal_ema']

        # 检测交叉
        crossover = False
        crossunder = False
        if state['prev_macd'] is not None and state['prev_signal'] is not None:
            if state['prev_macd'] <= state['prev_signal'] and macd > state['signal_ema']:
                crossover = True  # 金叉
            elif state['prev_macd'] >= state['prev_signal'] and macd < state['signal_ema']:
                crossunder = True  # 死叉

        state['prev_macd'] = macd
        state['prev_signal'] = state['signal_ema']

        # 归一化信号
        if market_data.close > 0:
            # 柱状图归一化
            hist_signal = np.tanh((histogram / market_data.close) * 50)

            # MACD线归一化
            macd_signal = np.tanh((macd / market_data.close) * 30)

            # 交叉信号
            cross_signal = 0.0
            if crossover:
                cross_signal = 0.4
            elif crossunder:
                cross_signal = -0.4

            signal = hist_signal * 0.4 + macd_signal * 0.4 + cross_signal * 0.2

            return float(np.clip(signal, -1, 1))

        return 0.0

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"MACD强买入: {value:.4f}"
        elif value > 0:
            return f"MACD偏多: {value:.4f}"
        elif value < -0.5:
            return f"MACD强卖出: {value:.4f}"
        elif value < 0:
            return f"MACD偏空: {value:.4f}"
        return f"MACD中性: {value:.4f}"

    def __str__(self) -> str:
        return f"MacdDailyWeeklyFactor(Macd_Daily_Weekly)"
