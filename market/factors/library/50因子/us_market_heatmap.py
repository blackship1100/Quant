#!/usr/bin/env python3
"""美股热力图 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class UsMarketHeatmapFactor(BaseFactor):
    """市场热力图 - 基于价格和成交量的综合强度

    原理: 综合多个维度评估市场强度
    - 价格动量: 短期和长期趋势
    - 成交量强度: 相对平均成交量
    - 波动率: ATR相对强度
    - 趋势一致性: 多周期趋势对齐

    输出热力值: -1(极冷/弱势) 到 +1(极热/强势)
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.short_period = params.get('short_period', 10)
        self.long_period = params.get('long_period', 30)
        self.volume_period = params.get('volume_period', 20)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return max(self.long_period, self.volume_period) + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'close_history': deque(maxlen=self.long_period + 5),
                'volume_history': deque(maxlen=self.volume_period + 5),
                'prev_close': None,
                'atr': None,
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        current_volume = market_data.volume

        state['close_history'].append(current_close)
        state['volume_history'].append(current_volume)

        # 计算ATR
        if state['prev_close'] is not None:
            tr = max(
                current_high - current_low,
                abs(current_high - state['prev_close']),
                abs(current_low - state['prev_close'])
            )
            alpha = 1.0 / 14
            if state['atr'] is None:
                state['atr'] = tr
            else:
                state['atr'] = alpha * tr + (1 - alpha) * state['atr']

        state['prev_close'] = current_close

        if state['count'] < self.long_period:
            return None

        closes = list(state['close_history'])
        volumes = list(state['volume_history'])

        # 1. 价格动量 (短期和长期)
        short_momentum = (closes[-1] - closes[-self.short_period]) / closes[-self.short_period] if closes[-self.short_period] > 0 else 0
        long_momentum = (closes[-1] - closes[-self.long_period]) / closes[-self.long_period] if closes[-self.long_period] > 0 else 0

        momentum_signal = np.tanh((short_momentum * 0.6 + long_momentum * 0.4) * 15)

        # 2. 趋势一致性 (短期和长期方向是否一致)
        consistency_boost = 0.0
        if (short_momentum > 0 and long_momentum > 0):
            consistency_boost = 0.3  # 双多头
        elif (short_momentum < 0 and long_momentum < 0):
            consistency_boost = -0.3  # 双空头

        # 3. 成交量强度
        if len(volumes) >= self.volume_period:
            avg_volume = sum(volumes[-self.volume_period:]) / self.volume_period
            volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1.0

            # 成交量放大: 趋势确认
            if volume_ratio > 1.5:
                volume_signal = 0.2 * np.sign(short_momentum)
            elif volume_ratio > 1.2:
                volume_signal = 0.1 * np.sign(short_momentum)
            elif volume_ratio < 0.5:
                volume_signal = -0.1 * np.sign(short_momentum)  # 量能衰竭
            else:
                volume_signal = 0.0
        else:
            volume_signal = 0.0

        # 4. 波动率调整
        volatility_factor = 0.0
        if state['atr'] is not None and current_close > 0:
            atr_ratio = state['atr'] / current_close
            # 高波动性: 增加不确定性，降低信号可靠性
            if atr_ratio > 0.03:  # 3%以上波动
                volatility_factor = -0.15
            elif atr_ratio < 0.01:  # 低波动
                volatility_factor = 0.05

        # 5. 价格位置 (相对于最近高低点)
        if len(closes) >= self.long_period:
            period_high = max(closes[-self.long_period:])
            period_low = min(closes[-self.long_period:])
            price_range = period_high - period_low

            if price_range > 0:
                price_position = (current_close - period_low) / price_range
                # 转换为热力信号: 接近高点=热(正), 接近低点=冷(负)
                position_heat = (price_position - 0.5) * 2
            else:
                position_heat = 0.0
        else:
            position_heat = 0.0

        # 综合热力信号
        heat_signal = (
            momentum_signal * 0.35 +
            consistency_boost * 0.20 +
            volume_signal * 0.15 +
            position_heat * 0.20 +
            volatility_factor * 0.10
        )

        return float(np.clip(heat_signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.7:
            return f"市场极热(强势): {value:.4f}"
        elif value > 0.3:
            return f"市场温热(偏强): {value:.4f}"
        elif value > 0:
            return f"市场微温: {value:.4f}"
        elif value < -0.7:
            return f"市场极冷(弱势): {value:.4f}"
        elif value < -0.3:
            return f"市场偏冷(偏弱): {value:.4f}"
        elif value < 0:
            return f"市场微冷: {value:.4f}"
        return f"市场中性: {value:.4f}"

    def __str__(self) -> str:
        return f"UsMarketHeatmapFactor(Us_Market_Heatmap)"
