#!/usr/bin/env python3
"""
ChlaFancy因子 - 成交量加权的价格位置指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ChlaFancyFactor(BaseFactor):
    """
    ChlaFancy因子

    原理：
    - divnum = high - low (如果为0则设为NaN)
    - temp = (2*close - high - low) / divnum * quote_volume
    - factor = SUM(temp, n)

    因子特征：
    - 累计成交量加权的价格位置
    - 衡量价格在高低点之间的位置，并用成交额加权
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        ChlaFancy增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'temp_values': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 计算divnum
        divnum = market_data.high - market_data.low

        # 如果divnum为0，跳过该数据点
        if divnum == 0:
            state['temp_values'].append(0)
        else:
            # 计算temp
            temp = ((2 * market_data.close - market_data.high - market_data.low) /
                    divnum * market_data.quote_volume)
            state['temp_values'].append(temp)

        # 需要至少1个数据点
        if len(state['temp_values']) < 1:
            return None

        # 计算因子值（求和）
        result = sum(state['temp_values'])

        return result

    def __str__(self) -> str:
        return f"ChlaFancy({self.period})"
