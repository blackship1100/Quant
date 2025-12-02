#!/usr/bin/env python3
"""
Mac因子 - 双均线差值标准化

原始公式:
ma_short = close.rolling(n).mean()
ma_long = close.rolling(2*n).mean()
_mac = 10 * (ma_short - ma_long)
Mac = (_mac - _mac.rolling(n).min()) / (_mac.rolling(n).max() - _mac.rolling(n).min() + eps)

特征:
- 短期均线(n) vs 长期均线(2n)
- 差值乘以10放大
- Min-Max标准化
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MacFactor(BaseFactor):
    """
    Mac因子 - 均线收缩指标

    计算逻辑：
    1. 计算短期MA(n)和长期MA(2n)
    2. 差值乘以10
    3. Min-Max标准化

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
        """增量计算Mac因子"""
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.long_period),
                'close_sum_short': 0.0,
                'close_sum_long': 0.0,
                'mac_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['close_queue'].append(close)

        # 更新长期和
        state['close_sum_long'] += close
        if len(state['close_queue']) > self.long_period:
            state['close_sum_long'] -= state['close_queue'][0]

        # 需要足够长期数据
        if len(state['close_queue']) < self.long_period:
            # 累积短期和
            if len(state['close_queue']) <= self.period:
                state['close_sum_short'] += close
            else:
                state['close_sum_short'] += close
                state['close_sum_short'] -= state['close_queue'][-self.period - 1]
            return None

        # 更新短期和
        state['close_sum_short'] += close
        state['close_sum_short'] -= state['close_queue'][-self.period - 1]

        # 计算双均线
        ma_short = state['close_sum_short'] / self.period
        ma_long = state['close_sum_long'] / self.long_period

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
        return f"Mac({self.period})"
