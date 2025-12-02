#!/usr:bin/env python3
"""
Maamt因子 - 成交量相对均线偏离率

原始公式:
MAAMT = volume.rolling(n).mean()
Maamt = (volume - MAAMT) / MAAMT

特征:
- 成交量的移动平均线
- 当前成交量相对于均值的偏离程度
- 衡量成交量异常
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MaamtFactor(BaseFactor):
    """
    Maamt因子 - 成交量均线偏离率

    计算逻辑：
    1. 计算成交量的滚动均值
    2. 计算 (volume - MAAMT) / MAAMT

    参数：
    - period: 滚动窗口周期，默认40
    """

    def __init__(self, name: str, period: int = 40, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Maamt因子"""
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'volume_queue': deque(maxlen=self.period),
                'volume_sum': 0.0
            }

        state = self._states[symbol]

        # 更新队列和累计和
        if len(state['volume_queue']) == self.period:
            state['volume_sum'] -= state['volume_queue'][0]

        state['volume_queue'].append(volume)
        state['volume_sum'] += volume

        # 需要足够的数据
        if len(state['volume_queue']) < self.period:
            return None

        # 计算成交量均线
        maamt = state['volume_sum'] / self.period

        # 计算偏离率
        result = (volume - maamt) / (maamt + self.eps)

        return result

    def __str__(self) -> str:
        return f"Maamt({self.period})"
