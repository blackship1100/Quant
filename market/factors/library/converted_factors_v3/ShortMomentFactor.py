#!/usr/bin/env python3
"""
ShortMoment因子 - 低振幅动量
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ShortMomentFactor(BaseFactor):
    """
    ShortMoment因子 - 低振幅股票的动量

    原理：
    - 计算过去n期的涨跌幅和振幅
    - 按振幅排序，取振幅最小的70%
    - 计算这些低振幅期的涨跌幅之和

    因子特征：
    - 捕捉稳定上涨的动量
    - 排除高波动期的噪音
    - 反映趋势的持续性
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.lambda_ratio = 0.7  # 取70%低振幅数据
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        ShortMoment增量计算

        维护窗口记录(振幅, 涨跌幅)，排序后取低振幅部分求和
        """
        current_close = market_data.close
        current_high = market_data.high
        current_low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'last_close': current_close,
                'data_window': deque(maxlen=self.period)  # [(amplitude, return), ...]
            }
            return None

        state = self._states[symbol]

        # 计算涨跌幅
        ret = current_close / state['last_close'] - 1

        # 计算振幅
        amplitude = current_high / current_low - 1

        # 添加到窗口
        state['data_window'].append((amplitude, ret))
        state['last_close'] = current_close

        # 需要足够数据
        if len(state['data_window']) < self.period:
            return None

        # 转换为数组并按振幅排序
        data_array = np.array(state['data_window'])
        sorted_indices = np.argsort(data_array[:, 0])  # 按振幅排序
        sorted_data = data_array[sorted_indices]

        # 取低振幅的70%
        threshold = int(self.period * self.lambda_ratio)
        low_amplitude_data = sorted_data[:threshold]

        # 计算低振幅部分的涨跌幅之和
        result = np.sum(low_amplitude_data[:, 1])

        return result
