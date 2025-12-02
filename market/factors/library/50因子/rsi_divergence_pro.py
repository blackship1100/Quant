#!/usr/bin/env python3
"""RSI背离PRO版 - 原始Pine Script指标转换"""

import numpy as np
from typing import Optional, Dict, Any, Deque
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class RSIDivergenceProFactor(BaseFactor):
    """RSI背离PRO版 (RSI Divergence Pro)

    原理:
    1. 计算RSI指标 (14周期)
    2. 检测pivot high/low点
    3. 多级背离检测 (5个level):
       - 牛市背离: 价格创新低，但RSI未创新低
       - 熊市背离: 价格创新高,但RSI未创新高
       Level越高表示背离信号越强
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)

        self.rsi_period = params.get('rsi_period', 14)
        self.lbL = params.get('lbL', 15)  # Left bars for pivot
        self.lbR = params.get('lbR', 2)   # Right bars for pivot
        self.lookback_level = params.get('lookback_level', 5)  # Max divergence level

        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.rsi_period + self.lbL + self.lbR + 100

    def _calculate_rsi(self, price: float, prev_price: Optional[float],
                       prev_avg_gain: float, prev_avg_loss: float,
                       period: int, count: int) -> tuple:
        """计算RSI，使用RMA平滑"""
        if prev_price is None:
            return 50.0, 0.0, 0.0

        change = price - prev_price
        gain = max(change, 0)
        loss = max(-change, 0)

        # RMA (Wilder's smoothing)
        alpha = 1.0 / period
        if count < period:
            # 初始阶段使用SMA
            avg_gain = prev_avg_gain + gain
            avg_loss = prev_avg_loss + loss
            if count == period - 1:
                avg_gain /= period
                avg_loss /= period
        else:
            # 之后使用RMA
            avg_gain = alpha * gain + (1 - alpha) * prev_avg_gain
            avg_loss = alpha * loss + (1 - alpha) * prev_avg_loss

        if avg_loss < 1e-10:
            rsi = 100.0
        else:
            rs = avg_gain / avg_loss
            rsi = 100.0 - 100.0 / (1.0 + rs)

        return rsi, avg_gain, avg_loss

    def _find_pivot_low(self, values: Deque, lbL: int, lbR: int) -> bool:
        """查找pivot低点"""
        if len(values) < lbL + lbR + 1:
            return False

        center_idx = lbL
        center_val = values[center_idx]

        for i in range(lbL):
            if values[i] <= center_val:
                return False

        for i in range(center_idx + 1, center_idx + 1 + lbR):
            if i < len(values) and values[i] <= center_val:
                return False

        return True

    def _find_pivot_high(self, values: Deque, lbL: int, lbR: int) -> bool:
        """查找pivot高点"""
        if len(values) < lbL + lbR + 1:
            return False

        center_idx = lbL
        center_val = values[center_idx]

        for i in range(lbL):
            if values[i] >= center_val:
                return False

        for i in range(center_idx + 1, center_idx + 1 + lbR):
            if i < len(values) and values[i] >= center_val:
                return False

        return True

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        if symbol not in self._factor_states:
            max_history = self.lbL + self.lbR + 100
            self._factor_states[symbol] = {
                'prev_close': None,
                'avg_gain': 0.0,
                'avg_loss': 0.0,
                'rsi_history': deque(maxlen=max_history),
                'high_history': deque(maxlen=max_history),
                'low_history': deque(maxlen=max_history),
                # 存储历史pivot点的价格和RSI
                'pivot_lows': deque(maxlen=6),   # 最多存6个pivot low
                'pivot_highs': deque(maxlen=6),  # 最多存6个pivot high
                'count': 0,
                'last_bull_level': 0,
                'last_bear_level': 0,
                'bull_signal_bar': 0,
                'bear_signal_bar': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        # 1. 计算RSI
        rsi, state['avg_gain'], state['avg_loss'] = self._calculate_rsi(
            current_close, state['prev_close'],
            state['avg_gain'], state['avg_loss'],
            self.rsi_period, state['count']
        )
        state['prev_close'] = current_close

        # 2. 保存历史
        state['rsi_history'].append(rsi)
        state['high_history'].append(current_high)
        state['low_history'].append(current_low)

        # 需要足够数据
        if state['count'] < self.rsi_period + self.lbL + self.lbR:
            return None

        # 3. 检测pivot点
        plFound = self._find_pivot_low(state['rsi_history'], self.lbL, self.lbR)
        phFound = self._find_pivot_high(state['rsi_history'], self.lbL, self.lbR)

        # 4. 记录pivot点
        if plFound and self.lbR < len(state['low_history']) and self.lbR < len(state['rsi_history']):
            pivot_low_price = state['low_history'][self.lbR]
            pivot_low_rsi = state['rsi_history'][self.lbR]
            state['pivot_lows'].append((pivot_low_price, pivot_low_rsi))

        if phFound and self.lbR < len(state['high_history']) and self.lbR < len(state['rsi_history']):
            pivot_high_price = state['high_history'][self.lbR]
            pivot_high_rsi = state['rsi_history'][self.lbR]
            state['pivot_highs'].append((pivot_high_price, pivot_high_rsi))

        # 5. 多级背离检测
        bull_level = 0
        bear_level = 0

        # 牛市背离: 价格新低但RSI更高
        if plFound and len(state['pivot_lows']) >= 2:
            current_low_price, current_low_rsi = state['pivot_lows'][-1]

            # 检查各个level
            for level in range(1, min(self.lookback_level, len(state['pivot_lows']))):
                prev_low_price, prev_low_rsi = state['pivot_lows'][-(level + 1)]

                # 价格创新低但RSI更高
                if current_low_price < prev_low_price and current_low_rsi > prev_low_rsi:
                    # 检查是否比之前所有pivot都低/高
                    all_lower = True
                    all_higher = True
                    for i in range(1, level + 1):
                        check_price, check_rsi = state['pivot_lows'][-(i + 1)]
                        if current_low_price >= check_price:
                            all_lower = False
                        if current_low_rsi <= check_rsi:
                            all_higher = False

                    if all_lower and all_higher:
                        bull_level = level

        # 熊市背离: 价格新高但RSI更低
        if phFound and len(state['pivot_highs']) >= 2:
            current_high_price, current_high_rsi = state['pivot_highs'][-1]

            for level in range(1, min(self.lookback_level, len(state['pivot_highs']))):
                prev_high_price, prev_high_rsi = state['pivot_highs'][-(level + 1)]

                # 价格创新高但RSI更低
                if current_high_price > prev_high_price and current_high_rsi < prev_high_rsi:
                    all_higher = True
                    all_lower = True
                    for i in range(1, level + 1):
                        check_price, check_rsi = state['pivot_highs'][-(i + 1)]
                        if current_high_price <= check_price:
                            all_higher = False
                        if current_high_rsi >= check_rsi:
                            all_lower = False

                    if all_higher and all_lower:
                        bear_level = level

        # 记录最新背离信号
        if bull_level > 0:
            state['last_bull_level'] = bull_level
            state['bull_signal_bar'] = state['count']

        if bear_level > 0:
            state['last_bear_level'] = bear_level
            state['bear_signal_bar'] = state['count']

        # 6. 生成信号
        # 基于RSI值转换到[-1, 1]
        base_signal = (rsi - 50.0) / 50.0

        # 背离信号增强（level越高权重越大）
        signal_decay = 30  # 信号持续周期
        bull_strength = 0.0
        bear_strength = 0.0

        if state['bull_signal_bar'] > 0:
            bars_since_bull = state['count'] - state['bull_signal_bar']
            if bars_since_bull < signal_decay:
                decay_factor = 1.0 - bars_since_bull / signal_decay
                bull_strength = (state['last_bull_level'] / 5.0) * 0.5 * decay_factor

        if state['bear_signal_bar'] > 0:
            bars_since_bear = state['count'] - state['bear_signal_bar']
            if bars_since_bear < signal_decay:
                decay_factor = 1.0 - bars_since_bear / signal_decay
                bear_strength = (state['last_bear_level'] / 5.0) * 0.5 * decay_factor

        signal = base_signal + bull_strength - bear_strength

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.6:
            return f"强牛市背离: {value:.4f}"
        elif value > 0.2:
            return f"牛市背离: {value:.4f}"
        elif value > 0:
            return f"偏多: {value:.4f}"
        elif value < -0.6:
            return f"强熊市背离: {value:.4f}"
        elif value < -0.2:
            return f"熊市背离: {value:.4f}"
        elif value < 0:
            return f"偏空: {value:.4f}"
        return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"RSIDivergenceProFactor(RSI_Divergence_Pro)"
