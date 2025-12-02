#!/usr/bin/env python3
"""OBV区域 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ObvZonesFactor(BaseFactor):
    """On-Balance Volume (OBV) 区域

    原理:
    - OBV累积成交量: 价格上涨加volume，价格下跌减volume
    - OBV趋势与价格趋势对比
    - OBV与价格背离: 重要信号
    - 使用OBV的EMA判断趋势区域
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.ema_period = params.get('ema_period', 21)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.ema_period + 20

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'prev_close': None,
                'obv': 0.0,
                'obv_ema': None,
                'obv_history': deque(maxlen=20),
                'price_history': deque(maxlen=20),
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        current_close = market_data.close
        current_volume = market_data.volume

        # 计算OBV
        if state['prev_close'] is not None:
            if current_close > state['prev_close']:
                state['obv'] += current_volume
            elif current_close < state['prev_close']:
                state['obv'] -= current_volume
            # 价格不变时OBV不变

        state['prev_close'] = current_close
        state['obv_history'].append(state['obv'])
        state['price_history'].append(current_close)

        # 计算OBV的EMA
        alpha = 2.0 / (self.ema_period + 1.0)
        if state['obv_ema'] is None:
            state['obv_ema'] = state['obv']
        else:
            state['obv_ema'] = alpha * state['obv'] + (1 - alpha) * state['obv_ema']

        if state['count'] < self.ema_period:
            return None

        # 1. OBV相对于其EMA的位置
        obv_deviation = (state['obv'] - state['obv_ema']) / abs(state['obv_ema']) if abs(state['obv_ema']) > 1e-10 else 0
        obv_signal = np.tanh(obv_deviation * 2)

        # 2. OBV趋势
        if len(state['obv_history']) >= 10:
            obv_list = list(state['obv_history'])
            obv_trend = (obv_list[-1] - obv_list[-10]) / abs(obv_list[-10]) if abs(obv_list[-10]) > 1e-10 else 0
            obv_trend_signal = np.tanh(obv_trend * 3)
        else:
            obv_trend_signal = 0.0

        # 3. 价格趋势
        if len(state['price_history']) >= 10:
            price_list = list(state['price_history'])
            price_trend = (price_list[-1] - price_list[-10]) / price_list[-10] if price_list[-10] > 0 else 0
            price_trend_signal = np.tanh(price_trend * 10)
        else:
            price_trend_signal = 0.0

        # 4. 背离检测
        divergence_signal = 0.0
        if len(state['obv_history']) >= 10 and len(state['price_history']) >= 10:
            # 牛市背离: OBV上升但价格下跌
            if obv_trend_signal > 0.2 and price_trend_signal < -0.1:
                divergence_signal = 0.5  # 看涨背离
            # 熊市背离: OBV下降但价格上涨
            elif obv_trend_signal < -0.2 and price_trend_signal > 0.1:
                divergence_signal = -0.5  # 看跌背离

        # 综合信号
        signal = (
            obv_signal * 0.3 +
            obv_trend_signal * 0.35 +
            price_trend_signal * 0.15 +
            divergence_signal * 0.20
        )

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.6:
            return f"OBV强势区域(资金流入): {value:.4f}"
        elif value > 0:
            return f"OBV偏多: {value:.4f}"
        elif value < -0.6:
            return f"OBV弱势区域(资金流出): {value:.4f}"
        elif value < 0:
            return f"OBV偏空: {value:.4f}"
        return f"OBV中性: {value:.4f}"

    def __str__(self) -> str:
        return f"ObvZonesFactor(Obv_Zones)"
