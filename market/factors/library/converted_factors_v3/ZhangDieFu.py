#!/usr/bin/env python3
"""
ZhangDieFu因子 - 涨跌幅
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ZhangDieFuFactor(BaseFactor):
    """
    ZhangDieFu因子 - N周期涨跌幅

    原始公式:
    ZhangDieFu = close.pct_change(n)
    
    计算n周期前的价格变化率

    实现说明:
    - 使用deque保存历史收盘价
    - 计算当前价格相对于n周期前的百分比变化
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算ZhangDieFu因子"""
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

        result = (close - old_close) / old_close
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
