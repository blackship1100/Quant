#!/usr/bin/env python3
"""ABCD形态 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AbcdPatternsFactor(BaseFactor):
    """ABCD形态识别

    原理: 检测经典的ABCD形态 - 价格在关键点A-B-C-D形成特定比例关系
    - AB段和CD段应大致相等
    - BC回调应在38.2%-61.8%之间(斐波那契)
    - 检测到完整ABCD形态时发出信号
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.swing_period = params.get('swing_period', 5)  # 波动检测周期
        self.tolerance = params.get('tolerance', 0.15)  # 形态匹配容差
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.swing_period * 8 + 20

    def _find_swing_high(self, highs: deque, period: int) -> bool:
        """检测摆动高点"""
        if len(highs) < period * 2 + 1:
            return False
        center_idx = period
        center = highs[center_idx]
        for i in range(period):
            if highs[i] >= center or highs[center_idx + i + 1] >= center:
                return False
        return True

    def _find_swing_low(self, lows: deque, period: int) -> bool:
        """检测摆动低点"""
        if len(lows) < period * 2 + 1:
            return False
        center_idx = period
        center = lows[center_idx]
        for i in range(period):
            if lows[i] <= center or lows[center_idx + i + 1] <= center:
                return False
        return True

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            max_len = self.swing_period * 4 + 20
            self._factor_states[symbol] = {
                'high_history': deque(maxlen=max_len),
                'low_history': deque(maxlen=max_len),
                'close_history': deque(maxlen=max_len),
                'swing_highs': deque(maxlen=10),  # (price, bar_index)
                'swing_lows': deque(maxlen=10),
                'count': 0,
                'abcd_signal': 0.0,
                'signal_decay': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        state['high_history'].append(market_data.high)
        state['low_history'].append(market_data.low)
        state['close_history'].append(market_data.close)

        if state['count'] < self.swing_period * 2 + 1:
            return None

        # 检测摆动点
        if self._find_swing_high(state['high_history'], self.swing_period):
            swing_price = state['high_history'][self.swing_period]
            state['swing_highs'].append((swing_price, state['count'] - self.swing_period))

        if self._find_swing_low(state['low_history'], self.swing_period):
            swing_price = state['low_history'][self.swing_period]
            state['swing_lows'].append((swing_price, state['count'] - self.swing_period))

        # 检测ABCD形态 (牛市ABCD: L-H-L-H)
        if len(state['swing_lows']) >= 2 and len(state['swing_highs']) >= 2:
            # 获取最近的摆动点
            A_price, A_bar = state['swing_lows'][-2]  # 起始低点
            C_price, C_bar = state['swing_lows'][-1]  # 回调低点
            B_price, B_bar = state['swing_highs'][-2]  # 第一个高点
            D_price = market_data.close  # 当前价格作为D点候选

            # 确保顺序正确: A < B < C < D (时间顺序)
            if A_bar < B_bar < C_bar:
                # 计算AB和CD段长度
                AB_len = B_price - A_price
                CD_len = D_price - C_price
                BC_retracement = (B_price - C_price) / AB_len if AB_len > 0 else 0

                # ABCD形态条件:
                # 1. BC回调在38.2%-78.6%之间
                # 2. CD段长度与AB段相近 (0.618-1.618倍)
                if 0.382 <= BC_retracement <= 0.786:
                    cd_ab_ratio = CD_len / AB_len if AB_len > 0 else 0
                    if 0.618 <= cd_ab_ratio <= 1.618:
                        # 牛市ABCD完成
                        state['abcd_signal'] = 0.8
                        state['signal_decay'] = 20

        # 检测熊市ABCD (H-L-H-L)
        if len(state['swing_highs']) >= 2 and len(state['swing_lows']) >= 2:
            A_price, A_bar = state['swing_highs'][-2]
            C_price, C_bar = state['swing_highs'][-1]
            B_price, B_bar = state['swing_lows'][-2]
            D_price = market_data.close

            if A_bar < B_bar < C_bar:
                AB_len = A_price - B_price
                CD_len = C_price - D_price
                BC_retracement = (C_price - B_price) / AB_len if AB_len > 0 else 0

                if 0.382 <= BC_retracement <= 0.786:
                    cd_ab_ratio = CD_len / AB_len if AB_len > 0 else 0
                    if 0.618 <= cd_ab_ratio <= 1.618:
                        # 熊市ABCD完成
                        state['abcd_signal'] = -0.8
                        state['signal_decay'] = 20

        # 信号衰减
        signal = 0.0  # 默认值
        if state['signal_decay'] > 0:
            state['signal_decay'] -= 1
            decay_factor = state['signal_decay'] / 20.0
            signal = state['abcd_signal'] * decay_factor
        else:
            # 没有形态信号时，使用价格趋势
            if len(state['close_history']) >= 20:
                closes = list(state['close_history'])
                short_trend = (closes[-1] - closes[-5]) / closes[-5] if closes[-5] > 0 else 0
                long_trend = (closes[-1] - closes[-20]) / closes[-20] if closes[-20] > 0 else 0
                signal = (short_trend * 0.6 + long_trend * 0.4) * 5

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.6:
            return f"牛市ABCD形态: {value:.4f}"
        elif value > 0.2:
            return f"上涨趋势: {value:.4f}"
        elif value < -0.6:
            return f"熊市ABCD形态: {value:.4f}"
        elif value < -0.2:
            return f"下跌趋势: {value:.4f}"
        return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"AbcdPatternsFactor(Abcd_Patterns)"
