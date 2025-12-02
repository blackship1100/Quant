#!/usr/bin/env python3
"""
AtrLower因子 - ATR下轨

原始实现逻辑：
TR = max(HIGH-LOW, HIGH-CLOSE_1, CLOSE_1-LOW)
ATR = MA(TR, n)
MA_CLOSE = MA(CLOSE, n)
AtrLower = (MA_CLOSE - 0.2*n*ATR) / MA_CLOSE
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AtrLowerFactor(BaseFactor):
    """
    AtrLower因子 - 基于ATR的下轨指标

    原理：
    计算ATR的下轨位置相对于均价的比率
    TR = max(H-L, abs(H-C1), abs(L-C1))
    ATR = MA(TR, N)
    MA_CLOSE = MA(CLOSE, N)
    AtrLower = (MA_CLOSE - 0.2*N*ATR) / MA_CLOSE

    因子特征：
    - 动态压力位指标
    - 值通常 < 1
    - 值越小，下轨离均价越远
    - 可用于止盈位设置
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """AtrLower增量计算"""
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': None,
                'tr_values': deque(maxlen=self.period),
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]

        # 计算TR
        if state['last_close'] is not None:
            c1 = market_data.high - market_data.low
            c2 = abs(market_data.high - state['last_close'])
            c3 = abs(market_data.low - state['last_close'])
            tr = max(c1, c2, c3)
            state['tr_values'].append(tr)

        state['last_close'] = market_data.close
        state['closes'].append(market_data.close)

        if len(state['tr_values']) < self.period or len(state['closes']) < self.period:
            return None

        # 计算ATR
        atr = sum(state['tr_values']) / len(state['tr_values'])

        # 计算MA_CLOSE
        ma_close = sum(state['closes']) / len(state['closes'])

        if abs(ma_close) < 1e-8:
            return 0.0

        # 计算AtrLower
        dn = ma_close - 0.2 * self.period * atr
        result = dn / ma_close

        return float(result)

    def reset(self):
        self._states.clear()
