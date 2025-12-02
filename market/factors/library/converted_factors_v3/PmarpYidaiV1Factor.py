#!/usr/bin/env python3
"""
PmarpYidaiV1因子 - 价格相对均线排名百分比

原始公式:
sma = close.rolling(n).mean()
pmar = abs(close / sma)
对每个k线，计算当前pmar超过历史n个pmar的数量
pmarpSum = sum(1 if pmar > pmar.shift(k) else 0 for k in 1..n)
factor = pmarpSum / n * 100

特征:
- 当前价格偏离度在历史中的排名
- 返回百分比值0-100
- 衡量价格偏离的极端程度
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class PmarpYidaiV1Factor(BaseFactor):
    """
    PmarpYidaiV1因子 - 价格相对均线排名百分比

    计算逻辑:
    1. 计算收盘价n期均线
    2. 计算pmar = abs(close / sma)
    3. 统计当前pmar超过历史n个pmar的数量
    4. factor = (超过数量 / n) * 100

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算PmarpYidaiV1因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'pmar_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新close队列
        state['close_queue'].append(close)

        # 需要足够的数据
        if len(state['close_queue']) < self.period:
            return None

        # 计算sma
        sma = sum(state['close_queue']) / len(state['close_queue'])

        # 计算pmar
        pmar = abs(close / (sma + self.eps))
        state['pmar_queue'].append(pmar)

        # 需要足够的pmar数据
        if len(state['pmar_queue']) < self.period:
            return None

        # 统计当前pmar超过历史pmar的数量
        count = 0
        for historical_pmar in state['pmar_queue']:
            if pmar > historical_pmar:
                count += 1

        # 计算因子值
        result = (count / self.period) * 100.0

        return result

    def __str__(self) -> str:
        return f"PmarpYidaiV1({self.period})"
