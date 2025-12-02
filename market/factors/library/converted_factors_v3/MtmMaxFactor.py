#!/usr/bin/env python3
"""
MtmMax因子 - 动量减去历史最大动量

原始公式:
mtm = close / close.shift(n) - 1
up = mtm.rolling(n).max().shift(1)
MtmMax = mtm - up

特征:
- 计算当前动量相对于历史最大动量的位置
- 负值表示弱于历史最强
- 正值表示创新高
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmMaxFactor(BaseFactor):
    """
    MtmMax因子 - 动量相对历史最大值

    计算逻辑：
    1. 计算n期动量
    2. 计算历史最大动量(shift 1)
    3. 当前动量 - 历史最大动量

    参数：
    - period: 动量周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmMax因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'mtm_queue': deque(maxlen=self.period),
                'max_mtm_last': None
            }

        state = self._states[symbol]
        state['close_queue'].append(close)

        # 需要足够数据计算动量
        if len(state['close_queue']) < self.period + 1:
            return None

        # 计算动量
        old_close = state['close_queue'][0]
        mtm = (close - old_close) / (old_close + self.eps)

        # 更新动量队列
        state['mtm_queue'].append(mtm)

        # 需要足够的动量历史
        if len(state['mtm_queue']) < self.period:
            return None

        # 计算当前的最大动量(这将是下一次的up值)
        max_mtm_current = max(state['mtm_queue'])

        # 使用上一次的最大值
        if state['max_mtm_last'] is None:
            state['max_mtm_last'] = max_mtm_current
            return None

        # 计算因子值
        result = mtm - state['max_mtm_last']

        # 更新状态
        state['max_mtm_last'] = max_mtm_current

        return result

    def __str__(self) -> str:
        return f"MtmMax({self.period})"
