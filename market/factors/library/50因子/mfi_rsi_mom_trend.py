#!/usr/bin/env python3
"""MFI+RSI+Momentum - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MfiRsiMomTrendFactor(BaseFactor):
    """MFI+RSI+Momentum趋势组合

    原理:
    - RSI: 相对强弱指标
    - MFI: 资金流量指标 (考虑成交量的RSI)
    - Momentum: 价格动量
    - 三者结合判断趋势强度
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.rsi_period = params.get('rsi_period', 14)
        self.mfi_period = params.get('mfi_period', 14)
        self.mom_period = params.get('mom_period', 10)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return max(self.rsi_period, self.mfi_period, self.mom_period) + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'prev_close': None,
                'rsi_avg_gain': 0.0,
                'rsi_avg_loss': 0.0,
                'close_history': deque(maxlen=self.mom_period + 5),
                'tp_history': deque(maxlen=self.mfi_period),  # Typical Price
                'volume_history': deque(maxlen=self.mfi_period),
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1

        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        current_volume = market_data.volume

        state['close_history'].append(current_close)

        # 计算RSI
        rsi = 50.0
        if state['prev_close'] is not None:
            change = current_close - state['prev_close']
            gain = max(change, 0)
            loss = max(-change, 0)

            alpha = 1.0 / self.rsi_period
            if state['count'] <= self.rsi_period:
                state['rsi_avg_gain'] += gain
                state['rsi_avg_loss'] += loss
                if state['count'] == self.rsi_period:
                    state['rsi_avg_gain'] /= self.rsi_period
                    state['rsi_avg_loss'] /= self.rsi_period
            else:
                state['rsi_avg_gain'] = alpha * gain + (1 - alpha) * state['rsi_avg_gain']
                state['rsi_avg_loss'] = alpha * loss + (1 - alpha) * state['rsi_avg_loss']

            if state['rsi_avg_loss'] > 1e-10:
                rs = state['rsi_avg_gain'] / state['rsi_avg_loss']
                rsi = 100.0 - 100.0 / (1.0 + rs)

        state['prev_close'] = current_close

        # 计算MFI (Money Flow Index)
        typical_price = (current_high + current_low + current_close) / 3.0
        state['tp_history'].append(typical_price)
        state['volume_history'].append(current_volume)

        mfi = 50.0
        if len(state['tp_history']) >= self.mfi_period + 1:
            positive_flow = 0.0
            negative_flow = 0.0

            for i in range(1, len(state['tp_history'])):
                money_flow = state['tp_history'][i] * state['volume_history'][i]
                if state['tp_history'][i] > state['tp_history'][i-1]:
                    positive_flow += money_flow
                elif state['tp_history'][i] < state['tp_history'][i-1]:
                    negative_flow += money_flow

            if negative_flow > 0:
                mfi_ratio = positive_flow / negative_flow
                mfi = 100.0 - 100.0 / (1.0 + mfi_ratio)

        # 计算动量
        momentum = 0.0
        if len(state['close_history']) >= self.mom_period + 1:
            closes = list(state['close_history'])
            momentum = (closes[-1] - closes[-self.mom_period]) / closes[-self.mom_period] if closes[-self.mom_period] > 0 else 0

        if state['count'] < max(self.rsi_period, self.mfi_period, self.mom_period):
            return None

        # 归一化信号
        # RSI: 50中性，>70超买，<30超卖
        rsi_signal = (rsi - 50.0) / 50.0

        # MFI: 同RSI
        mfi_signal = (mfi - 50.0) / 50.0

        # Momentum
        mom_signal = np.tanh(momentum * 10)

        # 综合信号
        signal = rsi_signal * 0.35 + mfi_signal * 0.35 + mom_signal * 0.30

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.6:
            return f"RSI+MFI+动量强多: {value:.4f}"
        elif value > 0:
            return f"偏多: {value:.4f}"
        elif value < -0.6:
            return f"RSI+MFI+动量强空: {value:.4f}"
        elif value < 0:
            return f"偏空: {value:.4f}"
        return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"MfiRsiMomTrendFactor(Mfi_Rsi_Mom_Trend)"
