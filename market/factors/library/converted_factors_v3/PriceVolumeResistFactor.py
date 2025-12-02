#!/usr/bin/env python3
"""
PriceVolumeResist因子 - 价格突破阻力指标

原始公式:
close_shift = close.shift(n)
volume_shift = volume.shift(n)
close_ratio = abs((close - close_shift.rolling(n).mean()) / close_shift)
volume_ratio = (volume - volume_shift.rolling(n).mean()) / volume_shift
angle = close_ratio * volume_ratio
direction = 1 if angle >= 0 else -1
adj = 1 if angle >= 0 else inf
factor = close_ratio / volume_ratio * direction * adj / n

特征:
- 衡量价格变动与成交量变动的关系
- 量价同向时阻力小，反向时阻力大
- 时间窗口越长，指标越平滑
"""

from collections import deque
from typing import Optional, Dict, Any
import math
from market.factors.base import BaseFactor
from events import KlineEvent


class PriceVolumeResistFactor(BaseFactor):
    """
    PriceVolumeResist因子 - 价格突破阻力指标

    计算逻辑:
    1. 计算价格变动比率 = abs((close - mean(close_n)) / close_n)
    2. 计算成交量变动比率 = (volume - mean(volume_n)) / volume_n
    3. 若量价同向，factor = close_ratio / volume_ratio / n
    4. 若量价反向，factor = inf (突破毫不费力)

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算PriceVolumeResist因子"""
        close = market_data.close
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'volume_queue': deque(maxlen=self.period + 1),
                'close_shifted_queue': deque(maxlen=self.period),
                'volume_shifted_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['close_queue'].append(close)
        state['volume_queue'].append(volume)

        # 需要足够的数据
        if len(state['close_queue']) < self.period + 1:
            return None

        # 获取n期前的值
        close_shift = state['close_queue'][0]
        volume_shift = state['volume_queue'][0]

        # 更新shifted队列
        state['close_shifted_queue'].append(close_shift)
        state['volume_shifted_queue'].append(volume_shift)

        # 需要足够的shifted数据
        if len(state['close_shifted_queue']) < self.period:
            return None

        # 计算shifted均值
        close_shift_mean = sum(state['close_shifted_queue']) / len(state['close_shifted_queue'])
        volume_shift_mean = sum(state['volume_shifted_queue']) / len(state['volume_shifted_queue'])

        # 计算比率
        close_ratio = abs((close - close_shift_mean) / (close_shift + self.eps))
        volume_ratio = (volume - volume_shift_mean) / (volume_shift + self.eps)

        # 计算angle判断方向
        angle = close_ratio * volume_ratio

        # 计算因子值
        if angle < 0:
            # 量价方向不同，突破毫不费力
            result = float('inf')
        else:
            # 量价同向
            if abs(volume_ratio) < self.eps:
                result = 0.0
            else:
                result = close_ratio / volume_ratio / self.period

        return result

    def __str__(self) -> str:
        return f"PriceVolumeResist({self.period})"
