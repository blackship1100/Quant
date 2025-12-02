#!/usr/bin/env python3
"""
KdjD因子 - KDJ的D线

原始实现逻辑：
RSV = (CLOSE - MIN(LOW, N)) / (MAX(HIGH, N) - MIN(LOW, N)) * 100
K = EMA(RSV, com=2)  即alpha=1/3
D = EMA(K, com=2)    即alpha=1/3
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KdjDFactor(BaseFactor):
    """
    KdjD因子 - KDJ的D线

    原理：
    RSV = (CLOSE - MIN(LOW, N)) / (MAX(HIGH, N) - MIN(LOW, N)) * 100
    K = EMA(RSV, alpha=1/3)
    D = EMA(K, alpha=1/3)

    因子特征：
    - D线是K线的平滑版本，更平滑
    - 范围：0-100
    - D > 80: 超买
    - D < 20: 超卖
    - K上穿D：金叉，买入信号
    - K下穿D：死叉，卖出信号
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 1.0 / 3.0  # com=2对应alpha=1/(1+com)=1/3

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """KdjD增量计算"""
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'k_value': None,
                'd_value': None,
            }
            return None

        state = self._states[symbol]

        state['highs'].append(current_high)
        state['lows'].append(current_low)

        if len(state['highs']) < self.period:
            return None

        max_high = max(state['highs'])
        min_low = min(state['lows'])

        if abs(max_high - min_low) < 1e-8:
            rsv = 50.0
        else:
            rsv = (current_close - min_low) / (max_high - min_low) * 100.0

        if state['k_value'] is None:
            state['k_value'] = rsv
        else:
            state['k_value'] = self.alpha * rsv + (1 - self.alpha) * state['k_value']

        if state['d_value'] is None:
            state['d_value'] = state['k_value']
        else:
            state['d_value'] = self.alpha * state['k_value'] + (1 - self.alpha) * state['d_value']

        return float(state['d_value'])

    def reset(self):
        self._states.clear()
