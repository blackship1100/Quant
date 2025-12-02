#!/usr/bin/env python3
"""
MacV2因子 - 基于HL均值的双均线差值标准化

原始公式:
hl_avg = (high + low) * 0.5
ma_short = hl_avg.rolling(n).mean()
ma_long = hl_avg.rolling(2*n).mean()
_mac = 10 * (ma_short - ma_long)
MacV2 = (_mac - _mac.rolling(n).min()) / (_mac.rolling(n).max() - _mac.rolling(n).min() + eps)

特征:
- 使用(high+low)/2代替close
- 短期均线(n) vs 长期均线(2n)
- 差值乘以10放大并标准化
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MacV2Factor(BaseFactor):
    """
    MacV2因子 - 基于HL均值的均线收缩指标

    计算逻辑：
    1. 计算HL均值: (high + low) / 2
    2. 计算短期MA(n)和长期MA(2n)
    3. 差值乘以10并标准化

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
        """增量计算MacV2因子"""
        high = market_data.high
        low = market_data.low

        # 计算HL均值
        hl_avg = (high + low) * 0.5

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'hl_queue': deque(maxlen=self.long_period),
                'hl_sum_short': 0.0,
                'hl_sum_long': 0.0,
                'mac_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['hl_queue'].append(hl_avg)

        # 更新长期和
        state['hl_sum_long'] += hl_avg
        if len(state['hl_queue']) > self.long_period:
            state['hl_sum_long'] -= state['hl_queue'][0]

        # 需要足够长期数据
        if len(state['hl_queue']) < self.long_period:
            if len(state['hl_queue']) <= self.period:
                state['hl_sum_short'] += hl_avg
            else:
                state['hl_sum_short'] += hl_avg
                state['hl_sum_short'] -= state['hl_queue'][-self.period - 1]
            return None

        # 更新短期和
        state['hl_sum_short'] += hl_avg
        state['hl_sum_short'] -= state['hl_queue'][-self.period - 1]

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
        return f"MacV2({self.period})"
