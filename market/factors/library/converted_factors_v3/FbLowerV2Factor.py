#!/usr/bin/env python3
"""
FbLower_v2因子 - Fibonacci Bands下轨(2.618)
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class FbLowerV2Factor(BaseFactor):
    """
    FbLower_v2因子 - Fibonacci Bands下轨(2.618倍ATR)

    原理：
    - TR=MAX(HIGH-LOW,ABS(HIGH-REF(CLOSE,1)),ABS(LOW-REF(CLOSE,1)))
    - ATR=MA(TR,N)
    - MIDDLE=MA(CLOSE,N)
    - LOWER2=MIDDLE-2.618*ATR
    - FB指标类似于布林带，使用Fibonacci因子构造上下轨

    因子特征：
    - 使用2.618倍ATR作为下轨
    - 结合了波动率和Fibonacci数列
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        FbLower_v2实时计算 - 使用滚动窗口
        """
        high = market_data.high
        low = market_data.low
        close = market_data.close

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'close_queue': deque(maxlen=self.period),
                'tr_queue': deque(maxlen=self.period),
                'last_close': close
            }
            self._states[symbol]['high_queue'].append(high)
            self._states[symbol]['low_queue'].append(low)
            self._states[symbol]['close_queue'].append(close)
            return None

        state = self._states[symbol]

        # 计算TR
        tr1 = high - low
        tr2 = abs(high - state['last_close'])
        tr3 = abs(low - state['last_close'])
        tr = max(tr1, tr2, tr3)

        # 更新队列
        state['high_queue'].append(high)
        state['low_queue'].append(low)
        state['close_queue'].append(close)
        state['tr_queue'].append(tr)
        state['last_close'] = close

        # 需要足够数据
        if len(state['close_queue']) < self.period:
            return None

        # 计算ATR和MIDDLE
        atr = np.mean(state['tr_queue'])
        middle = np.mean(state['close_queue'])

        # 计算FbLower_v2 = MIDDLE - 2.618 * ATR
        result = middle - 2.618 * atr

        # 归一化 (0-1)
        recent_values = [middle - 2.618 * atr]
        if len(recent_values) >= 2:
            min_val = min(recent_values)
            max_val = max(recent_values)
            if max_val > min_val:
                result = (result - min_val) / (max_val - min_val)
            else:
                result = 0.5

        return result

    def __str__(self) -> str:
        return f"FbLowerV2({self.period})"
