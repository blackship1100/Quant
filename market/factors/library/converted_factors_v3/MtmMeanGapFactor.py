#!/usr/bin/env python3
"""
MtmMeanGap因子 - 动量均值除以Gap

原始公式:
mtm = close / close.shift(n) - 1
_g = 1 - abs((close - open) / (high - low + eps))
gap = _g.rolling(n).mean()
MtmMeanGap = mtm.rolling(n).mean() / (gap + eps)

特征:
- 动量均值除以Gap的均值
- Gap表示K线实体相对于总振幅的比例
- Gap越小(实体越大)，因子绝对值越大
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmMeanGapFactor(BaseFactor):
    """
    MtmMeanGap因子 - Gap调整的动量指标

    计算逻辑：
    1. 计算n期动量并求均值
    2. 计算Gap = 1 - |close-open|/(high-low) 并求均值
    3. 动量均值 / Gap均值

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
        """增量计算MtmMeanGap因子"""
        close = market_data.close
        open_price = market_data.open
        high = market_data.high
        low = market_data.low

        # 计算Gap
        gap_value = 1.0 - abs(close - open_price) / (high - low + self.eps)

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'mtm_queue': deque(maxlen=self.period),
                'mtm_sum': 0.0,
                'gap_queue': deque(maxlen=self.period),
                'gap_sum': 0.0
            }

        state = self._states[symbol]
        state['close_queue'].append(close)

        # 更新Gap队列
        if len(state['gap_queue']) == self.period:
            state['gap_sum'] -= state['gap_queue'][0]
        state['gap_queue'].append(gap_value)
        state['gap_sum'] += gap_value

        # 需要足够数据计算动量
        if len(state['close_queue']) < self.period + 1:
            return None

        # 计算动量
        old_close = state['close_queue'][0]
        mtm = (close - old_close) / (old_close + self.eps)

        # 更新动量队列和累计和
        if len(state['mtm_queue']) == self.period:
            state['mtm_sum'] -= state['mtm_queue'][0]
        state['mtm_queue'].append(mtm)
        state['mtm_sum'] += mtm

        # 需要足够的数据
        if len(state['mtm_queue']) < self.period:
            return None
        if len(state['gap_queue']) < self.period:
            return None

        # 计算均值
        mtm_mean = state['mtm_sum'] / self.period
        gap_mean = state['gap_sum'] / self.period

        # 计算因子值
        result = mtm_mean / (gap_mean + self.eps)

        return result

    def __str__(self) -> str:
        return f"MtmMeanGap({self.period})"
