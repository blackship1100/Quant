#!/usr/bin/env python3
"""
Arron因子 - Aroon Oscillator (阿隆振荡器)
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class ArronFactor(BaseFactor):
    """
    Arron因子

    原始公式:
    HIGH_LEN = N天内最高价距离当前日的天数
    LOW_LEN = N天内最低价距离当前日的天数
    ArronUp = (N - HIGH_LEN) / N * 100
    ArronDown = (N - LOW_LEN) / N * 100
    ArronOs = ArronUp - ArronDown
    Factor = zscore(ArronOs, N)

    实现说明:
    跟踪滑动窗口内最高价和最低价的位置，计算阿隆振荡器并标准化
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算因子"""
        high = market_data.high
        low = market_data.low

        if high is None or low is None:
            return None

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_history': deque(maxlen=self.period),
                'low_history': deque(maxlen=self.period),
                'arron_history': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['high_history'].append(high)
        state['low_history'].append(low)

        if len(state['high_history']) < self.period:
            return None

        # 找到最高价和最低价的位置（距离当前的天数）
        max_high = max(state['high_history'])
        min_low = min(state['low_history'])

        # 从后向前找，找到最近一次出现的位置
        high_len = 0
        for i in range(len(state['high_history']) - 1, -1, -1):
            if state['high_history'][i] == max_high:
                high_len = len(state['high_history']) - 1 - i
                break

        low_len = 0
        for i in range(len(state['low_history']) - 1, -1, -1):
            if state['low_history'][i] == min_low:
                low_len = len(state['low_history']) - 1 - i
                break

        # 计算ArronOs
        arron_os = (high_len - low_len) * 100.0 / self.period

        # 添加到历史
        state['arron_history'].append(arron_os)

        if len(state['arron_history']) < self.period:
            return None

        # 计算zscore
        mean = sum(state['arron_history']) / len(state['arron_history'])
        variance = sum((x - mean) ** 2 for x in state['arron_history']) / len(state['arron_history'])
        std = variance ** 0.5

        if std == 0:
            return 0.0

        zscore = (arron_os - mean) / std

        return zscore

    def reset(self):
        """重置状态"""
        self._states.clear()
