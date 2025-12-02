#!/usr/bin/env python3
"""
Skdj因子 - 慢速KDJ

原始实现逻辑：
RSV = (CLOSE - MIN(LOW, N)) / (MAX(HIGH, N) - MIN(LOW, N)) * 100
MARSV = EMA(RSV, com=2)
K = EMA(MARSV, com=2)
D = MA(K, 3)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class SkdjFactor(BaseFactor):
    """
    Skdj因子 - 慢速KDJ（Slow KDJ）

    原理：
    对RSV进行两次EMA平滑，然后再做SMA
    RSV = (CLOSE - MIN(LOW, N)) / (MAX(HIGH, N) - MIN(LOW, N)) * 100
    MARSV = EMA(RSV, com=2)  即alpha=1/3
    K = EMA(MARSV, com=2)    即alpha=1/3
    D = MA(K, 3)             简单移动平均

    因子特征：
    - SKDJ的K相当于标准KDJ的D
    - SKDJ的D相当于标准KDJ的D的MA
    - 更平滑，滞后性更强，但信号更可靠
    - D<40 且 K上穿D：买入信号
    - D>60 且 K下穿D：卖出信号
    """

    def __init__(self, name: str, period: int = 60, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 1.0 / 3.0  # com=2
        self.ma_period = 3

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """Skdj增量计算"""
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'marsv': None,
                'k_value': None,
                'k_history': deque(maxlen=self.ma_period),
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

        # 第一次EMA: MARSV
        if state['marsv'] is None:
            state['marsv'] = rsv
        else:
            state['marsv'] = self.alpha * rsv + (1 - self.alpha) * state['marsv']

        # 第二次EMA: K
        if state['k_value'] is None:
            state['k_value'] = state['marsv']
        else:
            state['k_value'] = self.alpha * state['marsv'] + (1 - self.alpha) * state['k_value']

        # 收集K值历史
        state['k_history'].append(state['k_value'])

        if len(state['k_history']) < self.ma_period:
            return None

        # MA(K, 3)
        d_value = sum(state['k_history']) / len(state['k_history'])

        return float(d_value)

    def reset(self):
        self._states.clear()
