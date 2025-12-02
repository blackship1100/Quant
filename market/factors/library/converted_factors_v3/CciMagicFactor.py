#!/usr/bin/env python3
"""
CciMagic因子 - 魔改CCI指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class CciMagicFactor(BaseFactor):
    """
    CciMagic因子

    原理：
    - high_ma = MA(high, n)
    - low_ma = MA(low, n)
    - close_ma = MA(close, n)
    - tp = (high_ma + low_ma + close_ma) / 3
    - ma = MA(tp, n)
    - md = MA(|ma - close_ma|, n)
    - factor = (tp - ma) / md / 0.015

    因子特征：
    - CCI的魔改版本，使用移动平均后的价格
    - 除数使用0.015作为常数
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        CciMagic增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'closes': deque(maxlen=self.period),
                'tps': deque(maxlen=self.period),
                'deviations': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['highs'].append(market_data.high)
        state['lows'].append(market_data.low)
        state['closes'].append(market_data.close)

        # 需要至少period个数据点
        if len(state['highs']) < self.period:
            return None

        # 计算各移动平均
        high_ma = np.mean(state['highs'])
        low_ma = np.mean(state['lows'])
        close_ma = np.mean(state['closes'])

        # 计算tp
        tp = (high_ma + low_ma + close_ma) / 3
        state['tps'].append(tp)

        if len(state['tps']) < self.period:
            return None

        # 计算ma
        ma = np.mean(state['tps'])

        # 计算md
        deviation = abs(ma - close_ma)
        state['deviations'].append(deviation)

        if len(state['deviations']) < self.period:
            return None

        md = np.mean(state['deviations'])

        # 计算因子值
        if md == 0:
            return None

        result = (tp - ma) / md / 0.015

        return result

    def __str__(self) -> str:
        return f"CciMagic({self.period})"
