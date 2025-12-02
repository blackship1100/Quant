#!/usr/bin/env python3
"""
Acs因子 - ADX标准差因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AcsFactor(BaseFactor):
    """
    Acs因子 - ADX归一化标准差

    原始公式:
    adx = ADX(high, low, close, n)
    adx_close = adx / close
    Acs = adx_close.rolling(n).std()

    由于ADX计算复杂，这里使用ATR/close作为简化替代

    实现说明:
    - 计算ATR（真实波动幅度）
    - 归一化：ATR / close
    - 计算归一化ATR的滚动标准差
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Acs因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': close,
                'atr': None,
                'atr_close_queue': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]

        # 计算TR (True Range)
        tr1 = high - low
        tr2 = abs(high - state['last_close'])
        tr3 = abs(low - state['last_close'])
        tr = max(tr1, tr2, tr3)
        
        state['last_close'] = close

        # 计算ATR (使用EMA)
        if state['atr'] is None:
            state['atr'] = tr
        else:
            state['atr'] = self.alpha * tr + (1 - self.alpha) * state['atr']

        # 归一化
        if abs(close) < 1e-10:
            atr_close = 0.0
        else:
            atr_close = state['atr'] / close

        state['atr_close_queue'].append(atr_close)

        if len(state['atr_close_queue']) < self.period:
            return None

        # 计算标准差
        atr_list = list(state['atr_close_queue'])
        mean = sum(atr_list) / len(atr_list)
        variance = sum((x - mean) ** 2 for x in atr_list) / len(atr_list)
        std = variance ** 0.5

        return float(std)

    def reset(self):
        """重置状态"""
        self._states.clear()
