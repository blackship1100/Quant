#!/usr/bin/env python3
"""EMA与DPO组合 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class EmaDpoFactor(BaseFactor):
    """EMA与Detrended Price Oscillator (DPO)组合

    原理:
    - DPO = Close - SMA(period/2 + 1周期前, period)
    - DPO去除价格趋势，显示周期性波动
    - 结合EMA判断趋势方向
    - DPO>0且EMA上升: 强买入; DPO<0且EMA下降: 强卖出
    """

    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.period = params.get('period', 21)
        self.ema_period = params.get('ema_period', 9)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.period + 20

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'close_history': deque(maxlen=self.period + 20),
                'ema': None,
                'dpo_history': deque(maxlen=10),
                'count': 0
            }

        state = self._factor_states[symbol]
        state['count'] += 1
        state['close_history'].append(market_data.close)

        # 计算EMA
        alpha = 2.0 / (self.ema_period + 1.0)
        if state['ema'] is None:
            state['ema'] = market_data.close
        else:
            state['ema'] = alpha * market_data.close + (1 - alpha) * state['ema']

        if state['count'] < self.period + self.period // 2 + 1:
            return None

        # 计算DPO
        # DPO查看period/2 + 1个周期前的SMA
        offset = self.period // 2 + 1
        closes = list(state['close_history'])

        # 需要足够的历史数据
        if len(closes) < self.period + offset:
            return None

        # 计算offset个周期前的SMA
        sma_data = closes[-(self.period + offset):-offset] if offset > 0 else closes[-self.period:]
        sma = sum(sma_data) / len(sma_data) if len(sma_data) > 0 else 0

        # DPO = 当前价格 - 过去的SMA
        dpo = market_data.close - sma

        state['dpo_history'].append(dpo)

        if len(state['dpo_history']) < 3:
            return None

        # 归一化DPO
        dpo_normalized = dpo / market_data.close if market_data.close > 0 else 0

        # EMA趋势
        if len(state['close_history']) >= 5:
            recent_closes = closes[-5:]
            ema_trend = (recent_closes[-1] - recent_closes[0]) / recent_closes[0] if recent_closes[0] > 0 else 0
        else:
            ema_trend = 0

        # DPO动量
        dpo_list = list(state['dpo_history'])
        dpo_momentum = (dpo_list[-1] - dpo_list[-3]) / abs(dpo_list[-3]) if abs(dpo_list[-3]) > 1e-10 else 0

        # 综合信号
        # DPO显示周期位置，EMA显示趋势
        dpo_signal = np.tanh(dpo_normalized * 30)
        ema_signal = np.tanh(ema_trend * 30)
        momentum_signal = np.tanh(dpo_momentum * 5)

        signal = dpo_signal * 0.4 + ema_signal * 0.4 + momentum_signal * 0.2

        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        if value > 0.5:
            return f"DPO上行+EMA上升: {value:.4f}"
        elif value > 0:
            return f"偏多: {value:.4f}"
        elif value < -0.5:
            return f"DPO下行+EMA下降: {value:.4f}"
        elif value < 0:
            return f"偏空: {value:.4f}"
        return f"中性: {value:.4f}"

    def __str__(self) -> str:
        return f"EmaDpoFactor(Ema_Dpo)"
