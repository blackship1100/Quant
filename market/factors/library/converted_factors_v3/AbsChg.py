#!/usr/bin/env python3
"""
AbsChg因子 - 绝对涨跌幅
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AbsChgFactor(BaseFactor):
    """
    AbsChg因子 - 绝对涨跌幅

    原始公式:
    AbsChg = abs(close.pct_change(16))
    
    计算16周期前的绝对价格变化率

    实现说明:
    - 使用deque保存历史收盘价
    - 计算当前价格相对于16周期前的绝对百分比变化
    """

    def __init__(self, name: str, period: int = 16, **params):
        super().__init__(name, period=period, **params)
        self.period = 16  # 固定使用16周期
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算AbsChg因子"""
        close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period + 1)
            }

        state = self._states[symbol]
        state['closes'].append(close)

        if len(state['closes']) < self.period + 1:
            return None

        old_close = state['closes'][0]
        if abs(old_close) < 1e-10:
            return 0.0

        result = abs((close - old_close) / old_close)
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
