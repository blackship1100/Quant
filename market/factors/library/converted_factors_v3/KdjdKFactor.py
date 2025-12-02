#!/usr/bin/env python3
"""
KdjdK因子 - KDJD双重随机指标的K值

原始公式:
N=20, M=60
LOW_N=MIN(LOW,N)
HIGH_N=MAX(HIGH,N)
Stochastics=(CLOSE-LOW_N)/(HIGH_N-LOW_N)*100
Stochastics_LOW=MIN(Stochastics,M)
Stochastics_HIGH=MAX(Stochastics,M)
Stochastics_DOUBLE=(Stochastics-Stochastics_LOW)/(Stochastics_HIGH-Stochastics_LOW)*100
K=SMA(Stochastics_DOUBLE,3,1)  使用com=2的EWM

KDJD可以看作KDJ的变形，对Stochastics进行二次归一化
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KdjdKFactor(BaseFactor):
    """
    KdjdK因子 - KDJD双重随机指标

    计算逻辑：
    1. 计算Stochastics = (close - rolling_min_low) / (rolling_max_high - rolling_min_low) * 100
    2. 对Stochastics进行二次归一化得到Stochastics_DOUBLE
    3. 对Stochastics_DOUBLE应用EWM(com=2)得到K值

    参数：
    - period: 基础周期，默认20 (对应原始N参数)
    - m_period: 二次归一化周期，默认60 (M=3*N)
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.m_period = period * 3  # M=60 when N=20

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

        # EWM参数
        self.alpha = 2.0 / (3.0 + 1.0)  # com=2 -> alpha=2/(com+1)

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算KdjdK因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'stochastics_queue': deque(maxlen=self.m_period),
                'k_ema': None
            }

        state = self._states[symbol]

        # 更新队列
        state['high_queue'].append(high)
        state['low_queue'].append(low)

        # 需要足够的数据计算Stochastics
        if len(state['high_queue']) < self.period:
            return None

        # 计算Stochastics
        low_n = min(state['low_queue'])
        high_n = max(state['high_queue'])

        if high_n - low_n < 1e-10:
            stochastics = 50.0  # 避免除零
        else:
            stochastics = (close - low_n) / (high_n - low_n) * 100.0

        state['stochastics_queue'].append(stochastics)

        # 需要足够的数据计算二次归一化
        if len(state['stochastics_queue']) < self.m_period:
            return None

        # 计算Stochastics_DOUBLE
        stochastics_low = min(state['stochastics_queue'])
        stochastics_high = max(state['stochastics_queue'])

        if stochastics_high - stochastics_low < 1e-10:
            stochastics_double = 50.0  # 避免除零
        else:
            stochastics_double = (stochastics - stochastics_low) / (stochastics_high - stochastics_low) * 100.0

        # EWM计算K值
        if state['k_ema'] is None:
            state['k_ema'] = stochastics_double
        else:
            state['k_ema'] = self.alpha * stochastics_double + (1 - self.alpha) * state['k_ema']

        return state['k_ema']

    def __str__(self) -> str:
        return f"KdjdK({self.period})"
