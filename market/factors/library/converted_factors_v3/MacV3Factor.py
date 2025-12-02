#!/usr/bin/env python3
"""
MacV3因子 - 基于滚动HL最值均值的双均线差值标准化

原始公式:
high_roll = high.rolling(n).max()
low_roll = low.rolling(n).min()
hl_avg = (high_roll + low_roll) * 0.5
ma_short = hl_avg.rolling(n).mean()
ma_long = hl_avg.rolling(2*n).mean()
_mac = 10 * (ma_short - ma_long)
MacV3 = (_mac - _mac.rolling(n).min()) / (_mac.rolling(n).max() - _mac.rolling(n).min() + eps)

特征:
- 先对high和low分别取滚动最值
- 再计算均值并双均线
- 与MacV2的区别：使用滚动最值而非实时价格
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MacV3Factor(BaseFactor):
    """
    MacV3因子 - 基于滚动HL最值的均线收缩指标

    计算逻辑：
    1. 计算high和low的滚动最大最小值
    2. 取均值: (max_high + min_low) / 2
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
        """增量计算MacV3因子"""
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'hl_avg_queue': deque(maxlen=self.long_period),
                'hl_sum_short': 0.0,
                'hl_sum_long': 0.0,
                'mac_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新high和low队列
        state['high_queue'].append(high)
        state['low_queue'].append(low)

        # 需要足够数据计算滚动最值
        if len(state['high_queue']) < self.period:
            return None

        # 计算滚动最值的均值
        max_high = max(state['high_queue'])
        min_low = min(state['low_queue'])
        hl_avg = (max_high + min_low) * 0.5

        # 更新hl_avg队列
        state['hl_avg_queue'].append(hl_avg)

        # 更新长期和
        state['hl_sum_long'] += hl_avg
        if len(state['hl_avg_queue']) > self.long_period:
            state['hl_sum_long'] -= state['hl_avg_queue'][0]

        # 需要足够长期数据
        if len(state['hl_avg_queue']) < self.long_period:
            if len(state['hl_avg_queue']) <= self.period:
                state['hl_sum_short'] += hl_avg
            else:
                state['hl_sum_short'] += hl_avg
                state['hl_sum_short'] -= state['hl_avg_queue'][-self.period - 1]
            return None

        # 更新短期和
        state['hl_sum_short'] += hl_avg
        state['hl_sum_short'] -= state['hl_avg_queue'][-self.period - 1]

        # 计算双均线
        ma_short = state['hl_sum_short'] / self.period
        ma_long = state['hl_sum_long'] / self.long_period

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
        return f"MacV3({self.period})"
