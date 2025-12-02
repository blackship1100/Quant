#!/usr/bin/env python3
"""
Grid因子 - 网格波动因子
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class GridFactor(BaseFactor):
    """
    Grid因子 - 网格波动因子

    原理：
    - MEDIAN = MA(CLOSE, N)
    - STD = STD(CLOSE, N)
    - GRID = (CLOSE - MEDIAN) / STD
    - GRID_MA = MA(GRID, N)
    - Signal = GRID_MA.pct_change(N)

    因子特征：
    - 标准化价格偏离
    - 变化率测量
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Grid实时计算
        """
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'grid_queue': deque(maxlen=self.period),
                'grid_ma_queue': deque(maxlen=self.period)
            }
            self._states[symbol]['close_queue'].append(close)
            return None

        state = self._states[symbol]

        # 更新队列
        state['close_queue'].append(close)

        # 需要足够数据
        if len(state['close_queue']) < self.period:
            return None

        # 计算MEDIAN和STD
        median = np.mean(state['close_queue'])
        std = np.std(state['close_queue'], ddof=0)

        # 计算GRID
        eps = 1e-9
        grid = (close - median) / (std + eps)

        # 处理inf和nan
        if np.isinf(grid) or np.isnan(grid):
            grid = 0.0

        state['grid_queue'].append(grid)

        # 需要足够的grid数据
        if len(state['grid_queue']) < self.period:
            return None

        # 计算GRID的移动平均
        grid_ma = np.mean(state['grid_queue'])
        state['grid_ma_queue'].append(grid_ma)

        # 需要足够的grid_ma数据计算pct_change
        if len(state['grid_ma_queue']) < self.period + 1:
            return None

        # 计算pct_change(N)
        old_value = list(state['grid_ma_queue'])[-self.period-1]
        if abs(old_value) > eps:
            signal = (grid_ma - old_value) / old_value
        else:
            signal = 0.0

        return signal

    def __str__(self) -> str:
        return f"Grid({self.period})"
