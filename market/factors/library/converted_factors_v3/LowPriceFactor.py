#!/usr/bin/env python3
"""
LowPrice因子 - 收盘价滚动均值(注意:原代码实际是close的均值,不是low)

原始公式:
LowPrice = close.rolling(n).mean()

特征:
- 尽管名字叫LowPrice，实际是收盘价的简单移动平均
- 标准的MA指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class LowPriceFactor(BaseFactor):
    """
    LowPrice因子 - 收盘价简单移动平均

    计算逻辑：
    1. 计算收盘价的滚动均值

    参数：
    - period: 滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算LowPrice因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'close_sum': 0.0
            }

        state = self._states[symbol]

        # 更新队列和累计和
        if len(state['close_queue']) == self.period:
            state['close_sum'] -= state['close_queue'][0]

        state['close_queue'].append(close)
        state['close_sum'] += close

        # 需要足够的数据
        if len(state['close_queue']) < self.period:
            return None

        # 计算均值
        result = state['close_sum'] / self.period

        return result

    def __str__(self) -> str:
        return f"LowPrice({self.period})"
