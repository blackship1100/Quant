#!/usr/bin/env python3
"""
Mssi因子 - 市场情绪平稳度指数 (Market Sentiment Stability Index)

原始公式:
max2here = high.rolling(n).max()
dd1here = abs(close / max2here - 1)
avg_max_drawdown = dd1here.rolling(n).mean()

min2here = low.rolling(n).min()
dd2here = abs(close / min2here - 1)
avg_reverse_drawdown = dd2here.rolling(n).mean()

Mssi = max(avg_max_drawdown, avg_reverse_drawdown)

特征:
- 取最大回撤和反向回撤的较大值
- 指标越小，趋势性越强
- 指标越大，震荡性越强
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MssiFactor(BaseFactor):
    """
    Mssi因子 - 市场情绪平稳度指标

    计算逻辑：
    1. 计算相对最高价的回撤并求均值
    2. 计算相对最低价的反向回撤并求均值
    3. 取两者的最大值

    参数：
    - period: 滚动周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Mssi因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'dd1_queue': deque(maxlen=self.period),
                'dd1_sum': 0.0,
                'dd2_queue': deque(maxlen=self.period),
                'dd2_sum': 0.0
            }

        state = self._states[symbol]

        # 更新队列
        state['high_queue'].append(high)
        state['low_queue'].append(low)

        # 需要足够数据
        if len(state['high_queue']) < self.period:
            return None

        # 计算最高价和最低价
        max2here = max(state['high_queue'])
        min2here = min(state['low_queue'])

        # 计算回撤
        dd1 = abs(close / (max2here + self.eps) - 1.0)
        dd2 = abs(close / (min2here + self.eps) - 1.0)

        # 更新dd1队列
        if len(state['dd1_queue']) == self.period:
            state['dd1_sum'] -= state['dd1_queue'][0]
        state['dd1_queue'].append(dd1)
        state['dd1_sum'] += dd1

        # 更新dd2队列
        if len(state['dd2_queue']) == self.period:
            state['dd2_sum'] -= state['dd2_queue'][0]
        state['dd2_queue'].append(dd2)
        state['dd2_sum'] += dd2

        # 需要足够的回撤数据
        if len(state['dd1_queue']) < self.period:
            return None

        # 计算均值
        avg_max_drawdown = state['dd1_sum'] / self.period
        avg_reverse_drawdown = state['dd2_sum'] / self.period

        # 取最大值
        result = max(avg_max_drawdown, avg_reverse_drawdown)

        return result

    def __str__(self) -> str:
        return f"Mssi({self.period})"
