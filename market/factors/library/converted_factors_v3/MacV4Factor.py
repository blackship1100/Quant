#!/usr/bin/env python3
"""
MacV4因子 - 基于HLC最值均值的双均线差值标准化

原始公式:
high_roll = high.rolling(n).max()
low_roll = low.rolling(n).min()
hlc_avg = (high_roll + low_roll + close) / 3
ma_short = hlc_avg.rolling(n).mean()
ma_long = hlc_avg.rolling(2*n).mean()
_mac = 10 * (ma_short - ma_long)
MacV4 = (_mac - _mac.rolling(n).min()) / (_mac.rolling(n).max() - _mac.rolling(n).min() + eps)

特征:
- 使用滚动最高价、最低价和收盘价的三者均值
- 类似典型价格但使用滚动最值
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MacV4Factor(BaseFactor):
    """
    MacV4因子 - 基于HLC最值的均线收缩指标

    计算逻辑：
    1. 计算high和low的滚动最大最小值
    2. 取HLC均值: (max_high + min_low + close) / 3
    3. 计算短期MA(n)和长期MA(2n)
    4. 差值乘以10并标准化

    参数：
    - period: 短期均线周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.long_period = 2 * period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MacV4因子"""
        high = market_data.high
        low = market_data.low
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'hlc_avg_queue': deque(maxlen=self.long_period),
                'hlc_sum_short': 0.0,
                'hlc_sum_long': 0.0,
                'mac_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新high和low队列
        state['high_queue'].append(high)
        state['low_queue'].append(low)

        # 需要足够数据计算滚动最值
        if len(state['high_queue']) < self.period:
            return None

        # 计算HLC均值
        max_high = max(state['high_queue'])
        min_low = min(state['low_queue'])
        hlc_avg = (max_high + min_low + close) / 3.0

        # 更新hlc_avg队列
        state['hlc_avg_queue'].append(hlc_avg)

        # 更新长期和
        state['hlc_sum_long'] += hlc_avg
        if len(state['hlc_avg_queue']) > self.long_period:
            state['hlc_sum_long'] -= state['hlc_avg_queue'][0]

        # 需要足够长期数据
        if len(state['hlc_avg_queue']) < self.long_period:
            if len(state['hlc_avg_queue']) <= self.period:
                state['hlc_sum_short'] += hlc_avg
            else:
                state['hlc_sum_short'] += hlc_avg
                state['hlc_sum_short'] -= state['hlc_avg_queue'][-self.period - 1]
            return None

        # 更新短期和
        state['hlc_sum_short'] += hlc_avg
        state['hlc_sum_short'] -= state['hlc_avg_queue'][-self.period - 1]

        # 计算双均线
        ma_short = state['hlc_sum_short'] / self.period
        ma_long = state['hlc_sum_long'] / self.long_period

        # 计算MAC
        mac = 10.0 * (ma_short - ma_long)
        state['mac_queue'].append(mac)

        # 需要足够的MAC数据标准化
        if len(state['mac_queue']) < self.period:
            return None

        # Min-Max标准化
        mac_min = min(state['mac_queue'])
        mac_max = max(state['mac_queue'])

        if mac_max - mac_min < self.eps:
            result = 0.5
        else:
            result = (mac - mac_min) / (mac_max - mac_min + self.eps)

        return result

    def __str__(self) -> str:
        return f"MacV4({self.period})"
