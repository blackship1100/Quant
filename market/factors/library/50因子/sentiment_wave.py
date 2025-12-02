#!/usr/bin/env python3
"""情绪波动指标 - Pine Script转换"""
import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent

class SentimentWaveFactor(BaseFactor):
    """情绪波动指标 - 基于价格波动率和成交量变化"""
    def __init__(self, name: str, **params):
        super().__init__(name, **params)
        self.period = params.get('period', 14)
        self._factor_states: Dict[str, Dict[str, Any]] = {}

    def get_required_history_length(self) -> int:
        return self.period + 10

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        if symbol not in self._factor_states:
            self._factor_states[symbol] = {
                'close_history': deque(maxlen=self.period+1),
                'volume_history': deque(maxlen=self.period+1),
                'count': 0
            }
        state = self._factor_states[symbol]
        state['count'] += 1
        state['close_history'].append(market_data.close)
        state['volume_history'].append(market_data.volume)

        if state['count'] < self.period:
            return None

        # 计算价格波动率
        closes = list(state['close_history'])
        returns = [(closes[i] - closes[i-1])/closes[i-1] for i in range(1, len(closes)) if closes[i-1] > 0]
        volatility = np.std(returns) if len(returns) > 0 else 0

        # 计算成交量变化
        volumes = list(state['volume_history'])
        avg_vol = np.mean(volumes)
        vol_ratio = volumes[-1] / avg_vol if avg_vol > 0 else 1

        # 综合情绪信号
        signal = (vol_ratio - 1) * 0.5 + volatility * 10
        return float(np.clip(signal, -1, 1))

    def interpret_value(self, value: float, **kwargs) -> str:
        return f"情绪波动: {value:.4f}"

    def __str__(self) -> str:
        return "SentimentWaveFactor(Sentiment_Wave)"
