#!/usr/bin/env python3
"""
LchcFancy因子 - 当前价格与历史高低价的相对位置

原始公式:
LchcFancy = -1 * low.rolling(n).min() / close - high.rolling(n).max() / close

特征:
- 衡量当前价格相对于历史区间的位置
- 负的最低价比率 - 最高价比率
- 当价格接近历史低点时，第一项绝对值变大
- 当价格接近历史高点时，第二项绝对值变大
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class LchcFancyFactor(BaseFactor):
    """
    LchcFancy因子 - 价格相对历史高低位的指标

    计算逻辑：
    1. 计算n期内的最低价和最高价
    2. 计算 -1 * min(low) / close - max(high) / close

    参数：
    - period: 滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算LchcFancy因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['high_queue'].append(high)
        state['low_queue'].append(low)

        # 需要足够的数据
        if len(state['high_queue']) < self.period:
            return None

        # 计算历史最高最低
        max_high = max(state['high_queue'])
        min_low = min(state['low_queue'])

        # 计算因子值
        result = -1.0 * min_low / (close + self.eps) - max_high / (close + self.eps)

        return result

    def __str__(self) -> str:
        return f"LchcFancy({self.period})"
