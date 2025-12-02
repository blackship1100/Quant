#!/usr/bin/env python3
"""多空分界线 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BullBearLineFactor(BaseFactor):
    """多空分界线

    原理: 使用SMA(13)和SMA(34)的交叉作为多空分界
    - 价格在SMA(13)上方且SMA(13)>SMA(34): 多头
    - 价格在SMA(13)下方且SMA(13)<SMA(34): 空头
    - 结合斜率判断趋势强度
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.fast_period = params.get('fast_period', 13)
        self.slow_period = params.get('slow_period', 34)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.slow_period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'close_history': deque(maxlen=self.slow_period + 5),
                'fast_sma': deque(maxlen=3),  # 保存最近3个值用于计算斜率
                'slow_sma': deque(maxlen=3),
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1
        state['close_history'].append(market_data.close)

        if state['count'] < self.slow_period:
            return None

        # 计算快速和慢速SMA
        closes = list(state['close_history'])
        fast_sma = sum(closes[-self.fast_period:]) / self.fast_period
        slow_sma = sum(closes[-self.slow_period:]) / self.slow_period

        state['fast_sma'].append(fast_sma)
        state['slow_sma'].append(slow_sma)

        if len(state['fast_sma']) < 3:
            return None

        # 计算SMA斜率 (趋势强度)
        fast_slope = (state['fast_sma'][-1] - state['fast_sma'][0]) / state['fast_sma'][0] if state['fast_sma'][0] > 0 else 0
        slow_slope = (state['slow_sma'][-1] - state['slow_sma'][0]) / state['slow_sma'][0] if state['slow_sma'][0] > 0 else 0

        # 价格相对于快线的位置
        price_vs_fast = (market_data.close - fast_sma) / fast_sma if fast_sma > 0 else 0

        # 快慢线的相对位置
        ma_diff = (fast_sma - slow_sma) / slow_sma if slow_sma > 0 else 0

        # 综合信号
        # 1. MA位置关系 (40%)
        ma_signal = np.tanh(ma_diff * 20)  # 归一化到[-1,1]

        # 2. 价格相对快线位置 (30%)
        price_signal = np.tanh(price_vs_fast * 15)

        # 3. 趋势强度 (30%)
        trend_strength = np.tanh((fast_slope + slow_slope) * 50)

        signal = ma_signal * 0.4 + price_signal * 0.3 + trend_strength * 0.3

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"强多头(价格在分界线上方): {value:.4f}"
        elif value > 0:
            return f"偏多: {value:.4f}"
        elif value < -0.5:
            return f"强空头(价格在分界线下方): {value:.4f}"
        elif value < 0:
            return f"偏空: {value:.4f}"
        return f"中性(在分界线附近): {value:.4f}"

    def __str__(self) -> str:
        return f"BullBearLineFactor(Bull_Bear_Line)"
