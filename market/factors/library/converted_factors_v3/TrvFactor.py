#!/usr/bin/env python3
"""
Trv因子 - 趋势速度指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TrvFactor(BaseFactor):
    """
    Trv因子 - 趋势速度指标（Trend Velocity）

    原理：
    - 计算MA的n期变化率
    - ma = MA(close, n)
    - trv = 100 * (ma - ma.shift(n)) / ma.shift(n)
    - 因子 = MA(trv, n)

    因子特征：
    - 衡量趋势的加速度
    - 正值表示趋势加速上涨
    - 负值表示趋势加速下跌
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Trv增量计算

        维护close窗口计算MA，维护MA历史计算变化率
        """
        current_close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_window': deque(maxlen=self.period),
                'ma_history': deque(maxlen=self.period + 1),
                'trv_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 添加close
        state['close_window'].append(current_close)

        # 需要足够数据计算MA
        if len(state['close_window']) < self.period:
            return None

        # 计算MA
        ma = np.mean(state['close_window'])

        # 添加MA到历史
        state['ma_history'].append(ma)

        # 需要足够数据计算trv
        if len(state['ma_history']) < self.period + 1:
            return None

        # 计算trv
        ma_list = list(state['ma_history'])
        ma_old = ma_list[0]
        if ma_old == 0:
            trv = 0.0
        else:
            trv = 100.0 * (ma - ma_old) / ma_old

        # 添加到trv窗口
        state['trv_window'].append(trv)

        # 需要足够数据
        if len(state['trv_window']) < self.period:
            return None

        # 计算因子
        result = np.mean(state['trv_window'])

        return result
