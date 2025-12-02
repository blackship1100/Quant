#!/usr/bin/env python3
"""
TrendZhangDieFu因子 - 单边趋势动量
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TrendZhangDieFuFactor(BaseFactor):
    """
    TrendZhangDieFu因子 - 单边趋势动量

    原理：
    - 计算涨跌幅和振幅
    - 单边趋势 = 涨跌幅 / 振幅（衡量趋势的单边性）
    - 因子 = 涨跌幅 * abs(单边趋势)

    因子特征：
    - 正值表示单边上涨
    - 负值表示单边下跌
    - 绝对值越大，趋势越明显
    - 使用shift(1)表示基于前一期数据
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        TrendZhangDieFu增量计算

        维护价格/high/low历史，计算单边趋势动量
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low
        eps = 1e-9

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_history': deque(maxlen=self.period + 1),
                'high_window': deque(maxlen=self.period),
                'low_window': deque(maxlen=self.period),
                'last_ret': None,
                'last_amplitude': None
            }

        state = self._states[symbol]

        # 添加价格
        state['close_history'].append(current_close)
        state['high_window'].append(current_high)
        state['low_window'].append(current_low)

        # 需要足够数据
        if len(state['close_history']) < self.period + 1:
            return None

        if len(state['high_window']) < self.period:
            return None

        # 计算涨跌幅（n期）
        close_list = list(state['close_history'])
        ret = close_list[-1] / close_list[0] - 1

        # 计算振幅（n期）
        max_high = np.max(state['high_window'])
        min_low = np.min(state['low_window'])
        amplitude = max_high / min_low - 1

        # 使用shift(1)，即返回上一期的值
        if state['last_ret'] is None:
            state['last_ret'] = ret
            state['last_amplitude'] = amplitude
            return None

        # 计算单边趋势
        trend = state['last_ret'] / (state['last_amplitude'] + eps)

        # 计算因子
        result = state['last_ret'] * abs(trend)

        # 更新状态
        state['last_ret'] = ret
        state['last_amplitude'] = amplitude

        return result
