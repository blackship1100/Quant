#!/usr/bin/env python3
"""
Copp因子 - Coppock Curve
用不同时间长度的价格变化率来衡量动量
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CoppFactor(BaseFactor):
    """Copp因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算Copp因子

        公式:
        RC = 100 * ((CLOSE - REF(CLOSE,N))/REF(CLOSE,N) + (CLOSE - REF(CLOSE,2*N))/REF(CLOSE,2*N))
        COPP = MA(RC, N)
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=2 * self.period + 1),
                'rc_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        close = market_data.close

        state['close_queue'].append(close)

        if len(state['close_queue']) < 2 * self.period + 1:
            return None

        # 计算RC
        close_n = state['close_queue'][-self.period - 1]
        close_2n = state['close_queue'][0]

        if close_n > 1e-9 and close_2n > 1e-9:
            rc = 100.0 * ((close - close_n) / close_n + (close - close_2n) / close_2n)
        else:
            rc = 0.0

        state['rc_queue'].append(rc)

        if len(state['rc_queue']) < self.period:
            return None

        # 计算MA(RC)
        return sum(state['rc_queue']) / len(state['rc_queue'])

    def reset(self):
        """重置状态"""
        self._states.clear()
