#!/usr/bin/env python3
"""
Sgcz因子 - 收高差值
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class SgczFactor(BaseFactor):
    """
    Sgcz因子 - 收盘价相对于高价均值的偏离

    原理：
    - 计算高价的移动平均
    - 公式: (close - MA(high, n)) / MA(high, n)
    - 衡量收盘价相对于高价趋势的位置

    因子特征：
    - 负值表示收盘价低于高价均值（偏弱）
    - 正值表示收盘价高于高价均值（偏强）
    - 反映价格强度
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Sgcz增量计算

        维护high窗口，计算均值，与close比较
        """
        current_close = market_data.close
        current_high = market_data.high
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 添加到窗口
        state['high_window'].append(current_high)

        # 需要足够数据
        if len(state['high_window']) < self.period:
            return None

        # 计算high均值
        high_mean = np.mean(state['high_window'])

        # 计算因子
        result = (current_close - high_mean) / (high_mean + eps)

        return result
