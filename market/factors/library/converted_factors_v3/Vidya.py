#!/usr/bin/env python3
"""
Vidya因子 - Variable Index Dynamic Average (可变指数动态平均)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class VidyaFactor(BaseFactor):
    """
    Vidya因子

    原始公式:
    VI = ABS(CLOSE - REF(CLOSE, N)) / SUM(ABS(CLOSE - REF(CLOSE, 1)), N)
    VIDYA = VI * CLOSE + (1 - VI) * REF(CLOSE, 1)
    Factor = CLOSE / VIDYA

    实现说明:
    使用效率比率(ER)调整权重，趋势强时权重大，振荡时权重小
    """

    def __init__(self, name: str, period: int = 10, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        close = market_data.close

        if close is None or close <= 0:
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_history': deque(maxlen=self.period + 1),
                'abs_diff_sum': 0.0,
                'vidya': close
            }
            state = self._states[symbol]
            state['close_history'].append(close)
            return None

        state = self._states[symbol]

        # 添加当前收盘价
        state['close_history'].append(close)

        if len(state['close_history']) < self.period + 1:
            return None

        # 计算ABS(CLOSE - REF(CLOSE, 1))的和
        abs_diff_sum = sum(abs(state['close_history'][i] - state['close_history'][i-1]) 
                          for i in range(1, len(state['close_history'])))

        # 计算ABS(CLOSE - REF(CLOSE, N))
        abs_diff_n = abs(close - state['close_history'][0])

        if abs_diff_sum == 0:
            return None

        # 计算VI (效率比率)
        vi = abs_diff_n / abs_diff_sum

        # 计算VIDYA
        prev_close = state['close_history'][-2]
        vidya = vi * close + (1 - vi) * prev_close

        state['vidya'] = vidya

        if vidya == 0:
            return None

        result = close / vidya

        return result

    def reset(self):
        """重置状态"""
        self._states.clear()
