#!/usr/bin/env python3
"""
Mm因子 - 快慢均线比率

原始公式:
ma_fast = close.rolling(n).mean()
ma_slow = close.rolling(5*n).mean()
Mm = ma_fast / (ma_slow + eps) - 1

特征:
- 快速均线(n) vs 慢速均线(5n)
- 比率减1得到相对偏离
- 简单的趋势强度指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MmFactor(BaseFactor):
    """
    Mm因子 - 快慢均线比率指标

    计算逻辑：
    1. 计算快速MA(n)和慢速MA(5n)
    2. 计算 ma_fast / ma_slow - 1

    参数：
    - period: 快速均线周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.slow_period = 5 * period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Mm因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.slow_period),
                'close_sum_fast': 0.0,
                'close_sum_slow': 0.0
            }

        state = self._states[symbol]
        state['close_queue'].append(close)

        # 更新慢速和
        state['close_sum_slow'] += close
        if len(state['close_queue']) > self.slow_period:
            state['close_sum_slow'] -= state['close_queue'][0]

        # 需要足够慢速数据
        if len(state['close_queue']) < self.slow_period:
            # 累积快速和
            if len(state['close_queue']) <= self.period:
                state['close_sum_fast'] += close
            else:
                state['close_sum_fast'] += close
                state['close_sum_fast'] -= state['close_queue'][-self.period - 1]
            return None

        # 更新快速和
        state['close_sum_fast'] += close
        state['close_sum_fast'] -= state['close_queue'][-self.period - 1]

        # 计算双均线
        ma_fast = state['close_sum_fast'] / self.period
        ma_slow = state['close_sum_slow'] / self.slow_period

        # 计算比率
        result = ma_fast / (ma_slow + self.eps) - 1.0

        return result

    def __str__(self) -> str:
        return f"Mm({self.period})"
