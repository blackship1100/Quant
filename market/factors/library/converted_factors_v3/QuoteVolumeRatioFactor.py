#!/usr/bin/env python3
"""
QuoteVolumeRatio因子 - 成交额相对比率

原始公式:
factor = quote_volume / quote_volume.rolling(n).mean()

特征:
- 当前成交额相对于均值的比率
- 衡量成交活跃度
- >1表示成交放大，<1表示成交萎缩
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class QuoteVolumeRatioFactor(BaseFactor):
    """
    QuoteVolumeRatio因子 - 成交额相对比率

    计算逻辑:
    1. 计算quote_volume的n期均值
    2. factor = quote_volume / mean(quote_volume_n)

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算QuoteVolumeRatio因子"""
        quote_volume = market_data.quote_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'quote_volume_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['quote_volume_queue'].append(quote_volume)

        # 需要足够的数据
        if len(state['quote_volume_queue']) < self.period:
            return None

        # 计算均值
        volume_mean = sum(state['quote_volume_queue']) / len(state['quote_volume_queue'])

        # 计算因子值
        result = quote_volume / (volume_mean + self.eps)

        return result

    def __str__(self) -> str:
        return f"QuoteVolumeRatio({self.period})"
