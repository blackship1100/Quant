#!/usr/bin/env python3
"""
Pos因子 - 简单均线类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class PosFactor(BaseFactor):
    """
    Pos因子

    原理:
    N=100
        PRICE=(CLOSE-REF(CLOSE,N))/REF(CLOSE,N)
        POS=(PRICE-MIN(PRICE,N))/(MAX(PRICE,N)-MIN(PRICE,N))
        POS 指标衡量当前的 N 天收益率在过去 N 天的 N 天收益率最大值和
        最小值之间的位置。当 POS 上穿 80 时产生买入信号；当 POS 下穿
        20 时产生卖出信号。

    实现说明:
    - 类型: 简单均线类因子
    - 计算方式: 基于滚动窗口的统计
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑
    """

    def __init__(self, name: str, period: int = 100, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]
        state['closes'].append(current_close)

        if len(state['closes']) < self.period:
            return None

        # TODO: 根据原始公式调整计算逻辑
        ma = sum(state['closes']) / len(state['closes'])

        if abs(ma) < 1e-8:
            return 0.0

        result = current_close / ma - 1.0
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
