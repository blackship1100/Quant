#!/usr/bin/env python3
"""高低点识别 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class HighLowPointsFactor(BaseFactor):
    """高低点识别

    原理: 识别价格的局部高点和低点
    - 使用左右bars检测pivot high/low
    - 连续创新高: 上升趋势
    - 连续创新低: 下降趋势
    - 高点降低+低点降低: 下跌趋势
    - 高点升高+低点升高: 上涨趋势
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.left_bars = params.get('left_bars', 5)
        self.right_bars = params.get('right_bars', 5)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return (self.left_bars + self.right_bars) * 4 + 20

    def _is_pivot_high(self, highs: deque) -> bool:
        """检测pivot高点"""
        if len(highs) < self.left_bars + self.right_bars + 1:
            return False
        center = highs[self.left_bars]
        for i in range(self.left_bars):
            if highs[i] >= center:
                return False
        for i in range(self.left_bars + 1, self.left_bars + self.right_bars + 1):
            if i < len(highs) and highs[i] >= center:
                return False
        return True

    def _is_pivot_low(self, lows: deque) -> bool:
        """检测pivot低点"""
        if len(lows) < self.left_bars + self.right_bars + 1:
            return False
        center = lows[self.left_bars]
        for i in range(self.left_bars):
            if lows[i] <= center:
                return False
        for i in range(self.left_bars + 1, self.left_bars + self.right_bars + 1):
            if i < len(lows) and lows[i] <= center:
                return False
        return True

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            window = self.left_bars + self.right_bars + 1
            self._factor_states[symbol] = {
                'high_window': deque(maxlen=window),
                'low_window': deque(maxlen=window),
                'recent_highs': deque(maxlen=5),  # 最近的5个pivot high
                'recent_lows': deque(maxlen=5),   # 最近的5个pivot low
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        state['high_window'].append(market_data.high)
        state['low_window'].append(market_data.low)

        if state['count'] < self.left_bars + self.right_bars + 1:
            return None

        # 检测pivot点
        if self._is_pivot_high(state['high_window']):
            pivot_high = state['high_window'][self.left_bars]
            state['recent_highs'].append(pivot_high)

        if self._is_pivot_low(state['low_window']):
            pivot_low = state['low_window'][self.left_bars]
            state['recent_lows'].append(pivot_low)

        # 分析高低点趋势
        signal = 0.0

        if len(state['recent_highs']) >= 3 and len(state['recent_lows']) >= 3:
            highs = list(state['recent_highs'])
            lows = list(state['recent_lows'])

            # 高点趋势
            high_trend = 0
            if highs[-1] > highs[-2] > highs[-3]:
                high_trend = 1  # 高点抬高
            elif highs[-1] < highs[-2] < highs[-3]:
                high_trend = -1  # 高点降低

            # 低点趋势
            low_trend = 0
            if lows[-1] > lows[-2] > lows[-3]:
                low_trend = 1  # 低点抬高
            elif lows[-1] < lows[-2] < lows[-3]:
                low_trend = -1  # 低点降低

            # 趋势判断
            if high_trend == 1 and low_trend == 1:
                signal = 0.8  # 上升趋势
            elif high_trend == -1 and low_trend == -1:
                signal = -0.8  # 下降趋势
            elif high_trend == 1 and low_trend == -1:
                signal = 0.3  # 震荡扩大
            elif high_trend == -1 and low_trend == 1:
                signal = -0.3  # 震荡收窄
            else:
                signal = (high_trend + low_trend) * 0.3

        # 当前价格相对于最近高低点的位置
        if len(state['recent_highs']) > 0 and len(state['recent_lows']) > 0:
            recent_high = state['recent_highs'][-1]
            recent_low = state['recent_lows'][-1]
            price_range = recent_high - recent_low

            if price_range > 0:
                price_position = (market_data.close - recent_low) / price_range
                # 接近高点: 可能回调; 接近低点: 可能反弹
                position_signal = (price_position - 0.5) * 0.4
                signal = signal * 0.7 + position_signal * 0.3

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.6:
            return f"高低点抬高(上升趋势): {value:.4f}"
        elif value > 0:
            return f"偏多: {value:.4f}"
        elif value < -0.6:
            return f"高低点降低(下降趋势): {value:.4f}"
        elif value < 0:
            return f"偏空: {value:.4f}"
        return f"震荡: {value:.4f}"

    def __str__(self) -> str:
        return f"HighLowPointsFactor(High_Low_Points)"
