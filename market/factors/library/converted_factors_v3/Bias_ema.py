#!/usr/bin/env python3
"""
Bias_ema因子 - 乖离率EMA版本
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Bias_emaFactor(BaseFactor):
    """
    Bias_ema因子 - 乖离率的EMA平滑版本

    原始公式:
    ma = close.rolling(n, min_periods=1).mean()
    bias = close / ma - 1
    bias_ema = bias.ewm(n, adjust=False).mean()

    实现说明:
    - 使用rolling计算收盘价的移动平均
    - 计算乖离率（价格偏离均线的程度）
    - 对乖离率进行EMA平滑
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Bias_ema因子"""
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
                'bias_ema': None
            }

        state = self._states[symbol]
        state['closes'].append(close)

        if len(state['closes']) < self.period:
            return None

        # 计算移动平均
        ma = sum(state['closes']) / len(state['closes'])
        
        if abs(ma) < 1e-10:
            bias = 0.0
        else:
            bias = close / ma - 1

        # 计算bias的EMA
        if state['bias_ema'] is None:
            state['bias_ema'] = bias
        else:
            state['bias_ema'] = self.alpha * bias + (1 - self.alpha) * state['bias_ema']

        return float(state['bias_ema'])

    def reset(self):
        """重置状态"""
        self._states.clear()
