#!/usr/bin/env python3
"""
LongMoment因子 - 长期切割动量

原始公式:
涨跌幅 = close.pct_change(n)
振幅 = (high / low) - 1
对每个滚动窗口(n*10):
  - 按振幅排序
  - 取振幅最小的70%
  - 对这部分的涨跌幅求和

特征:
- 长期窗口(n*10)
- 排除振幅最大的30%
- 聚焦低波动时期的趋势
- 切割选择策略

注意:
- 增量实现需要维护完整窗口数据进行排序
- 可能内存和计算开销较大
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class LongMomentFactor(BaseFactor):
    """
    LongMoment因子 - 低波动动量

    计算逻辑：
    1. 计算n期涨跌幅
    2. 计算振幅 = high/low - 1
    3. 在n*10窗口内，按振幅排序
    4. 取振幅最小的70%，对涨跌幅求和

    参数：
    - period: 基础周期，默认20
    - lambda_val: 切割比例，默认0.7
    """

    def __init__(self, name: str, period: int = 20, lambda_val: float = 0.7, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.long_period = period * 10
        self.lambda_val = lambda_val
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算LongMoment因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'data_window': deque(maxlen=self.long_period)  # 存储(振幅, 涨跌幅)
            }

        state = self._states[symbol]

        # 更新close队列
        state['close_queue'].append(close)

        # 需要足够数据计算涨跌幅
        if len(state['close_queue']) < self.period + 1:
            return None

        # 计算涨跌幅
        old_close = state['close_queue'][0]
        pct_change = (close - old_close) / (old_close + self.eps)

        # 计算振幅
        amplitude = (high / (low + self.eps)) - 1.0

        # 更新数据窗口
        state['data_window'].append((amplitude, pct_change))

        # 需要足够的长期窗口数据
        if len(state['data_window']) < self.long_period:
            return None

        # 按振幅排序
        sorted_data = sorted(state['data_window'], key=lambda x: x[0])

        # 计算切割点
        cutoff_idx = int(self.long_period * self.lambda_val)

        # 取振幅最小的70%，求涨跌幅和
        result = sum([item[1] for item in sorted_data[:cutoff_idx]])

        return result

    def __str__(self) -> str:
        return f"LongMoment({self.period})"
