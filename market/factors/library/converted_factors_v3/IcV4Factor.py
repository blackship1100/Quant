#!/usr/bin/env python3
"""
Ic_v4因子 - Ichimoku Cloud v4 (归一化相对位置)
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class IcV4Factor(BaseFactor):
    """
    Ic_v4因子 - Ichimoku Cloud v4 (归一化相对位置)

    原理：
    - TS = (MAX(HIGH,N) + MIN(LOW,N)) / 2
    - KS = (MAX(HIGH,2N) + MIN(LOW,2N)) / 2
    - SPAN_A = (TS + KS) / 2
    - SPAN_B = (MAX(HIGH,3N) + MIN(LOW,3N)) / 2
    - Signal = (CLOSE - SPAN_B) / (SPAN_A - SPAN_B)
    - 归一化到[0, 1]

    因子特征：
    - 价格在云图中的归一化相对位置
    - 结合Ic_v2的逻辑和归一化
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.period2 = 2 * period
        self.period3 = 3 * period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        Ic_v4实时计算
        """
        high = market_data.high
        low = market_data.low
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue1': deque(maxlen=self.period),
                'low_queue1': deque(maxlen=self.period),
                'high_queue2': deque(maxlen=self.period2),
                'low_queue2': deque(maxlen=self.period2),
                'high_queue3': deque(maxlen=self.period3),
                'low_queue3': deque(maxlen=self.period3),
                'signal_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['high_queue1'].append(high)
        state['low_queue1'].append(low)
        state['high_queue2'].append(high)
        state['low_queue2'].append(low)
        state['high_queue3'].append(high)
        state['low_queue3'].append(low)

        # 需要足够数据
        if len(state['high_queue1']) < self.period:
            return None
        if len(state['high_queue2']) < self.period2:
            return None
        if len(state['high_queue3']) < self.period3:
            return None

        # 计算TS
        max_high_1 = max(state['high_queue1'])
        min_low_1 = min(state['low_queue1'])
        ts = (max_high_1 + min_low_1) / 2.0

        # 计算KS
        max_high_2 = max(state['high_queue2'])
        min_low_2 = min(state['low_queue2'])
        ks = (max_high_2 + min_low_2) / 2.0

        # 计算SPAN_A
        span_a = (ts + ks) / 2.0

        # 计算SPAN_B
        max_high_3 = max(state['high_queue3'])
        min_low_3 = min(state['low_queue3'])
        span_b = (max_high_3 + min_low_3) / 2.0

        # 计算信号 = (CLOSE - SPAN_B) / (SPAN_A - SPAN_B)
        eps = 1e-9
        signal = (close - span_b) / (span_a - span_b + eps)
        state['signal_queue'].append(signal)

        # 归一化 (0-1)
        if len(state['signal_queue']) >= 2:
            min_val = min(state['signal_queue'])
            max_val = max(state['signal_queue'])
            if max_val > min_val:
                result = (signal - min_val) / (max_val - min_val + eps)
            else:
                result = 0.5
        else:
            result = 0.5

        return result

    def __str__(self) -> str:
        return f"IcV4({self.period})"
