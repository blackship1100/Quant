#!/usr/bin/env python3
"""
Micd因子 - 价格变化均线差值比率

原始公式:
MI = close - close.shift(1)
MIMMA = MI.rolling(n).mean()
MIMMA_MA1 = MIMMA.shift(1).rolling(n).mean()
MIMMA_MA2 = MIMMA.shift(1).rolling(2*n).mean()
DIF = MIMMA_MA1 - MIMMA_MA2
MICD = DIF.rolling(n).mean()
Micd = DIF / MICD

特征:
- 基于价格变化的多重平滑
- 类似MACD的思想但基于价格变化
- DIF除以MICD得到相对强度
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MicdFactor(BaseFactor):
    """
    Micd因子 - 价格变化多重平滑差值比率

    计算逻辑：
    1. 计算价格变化MI并求均值MIMMA
    2. 对MIMMA.shift(1)分别求短期和长期均值
    3. 计算DIF = MA1 - MA2
    4. 计算MICD = DIF的均值
    5. 返回 DIF / MICD

    参数：
    - period: 滚动周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.long_period = 2 * period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Micd因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_last': None,
                'mi_queue': deque(maxlen=self.period),
                'mi_sum': 0.0,
                'mimma_queue': deque(maxlen=self.long_period + 1),  # 需要shift(1)
                'dif_queue': deque(maxlen=self.period),
                'dif_sum': 0.0
            }

        state = self._states[symbol]

        # 计算MI
        if state['close_last'] is None:
            state['close_last'] = close
            return None

        mi = close - state['close_last']
        state['close_last'] = close

        # 更新MI队列和累计和
        if len(state['mi_queue']) == self.period:
            state['mi_sum'] -= state['mi_queue'][0]
        state['mi_queue'].append(mi)
        state['mi_sum'] += mi

        # 需要足够数据计算MIMMA
        if len(state['mi_queue']) < self.period:
            return None

        # 计算MIMMA
        mimma = state['mi_sum'] / self.period
        state['mimma_queue'].append(mimma)

        # 需要足够数据计算MA1和MA2
        if len(state['mimma_queue']) < self.long_period + 1:
            return None

        # 获取shift(1)后的MIMMA序列
        mimma_shifted = list(state['mimma_queue'])[:-1]  # 去掉最后一个(shift 1)

        # 计算MA1和MA2
        mimma_ma1 = sum(mimma_shifted[-self.period:]) / self.period
        mimma_ma2 = sum(mimma_shifted[-self.long_period:]) / self.long_period

        # 计算DIF
        dif = mimma_ma1 - mimma_ma2

        # 更新DIF队列
        if len(state['dif_queue']) == self.period:
            state['dif_sum'] -= state['dif_queue'][0]
        state['dif_queue'].append(dif)
        state['dif_sum'] += dif

        # 需要足够的DIF数据
        if len(state['dif_queue']) < self.period:
            return None

        # 计算MICD
        micd = state['dif_sum'] / self.period

        # 计算因子值
        result = dif / (micd + self.eps)

        return result

    def __str__(self) -> str:
        return f"Micd({self.period})"
