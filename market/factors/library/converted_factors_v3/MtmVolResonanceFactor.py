#!/usr/bin/env python3
"""
MtmVolResonance因子 - 动量与成交量变化共振

原始公式:
mtm = close / close.shift(n) - 1
mtm_mean = mtm.rolling(n).mean()
quote_volume_mean = quote_volume.rolling(n).mean()
quote_volume_change = quote_volume / quote_volume_mean
quote_volume_change_mean = quote_volume_change.rolling(n).mean()
factor = mtm_mean * quote_volume_change_mean

特征:
- 动量均值与成交量变化共振
- 成交量变化的相对比率
- 动量与成交量变化的乘积
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmVolResonanceFactor(BaseFactor):
    """
    MtmVolResonance因子 - 动量与成交量变化共振

    计算逻辑:
    1. 计算n期动量 mtm = close/close_n - 1
    2. 计算mtm均值
    3. 计算成交量变化 = quote_volume / mean(quote_volume_n)
    4. 计算成交量变化均值
    5. factor = mtm_mean * quote_volume_change_mean

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmVolResonance因子"""
        close = market_data.close
        quote_volume = market_data.quote_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'quote_volume_queue': deque(maxlen=self.period),
                'mtm_queue': deque(maxlen=self.period),
                'volume_change_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['close_queue'].append(close)
        state['quote_volume_queue'].append(quote_volume)

        # 需要足够的数据
        if len(state['close_queue']) < self.period + 1:
            return None

        # 计算mtm
        close_n = state['close_queue'][0]
        mtm = close / (close_n + self.eps) - 1.0
        state['mtm_queue'].append(mtm)

        # 计算quote_volume均值
        qv_mean = sum(state['quote_volume_queue']) / len(state['quote_volume_queue'])

        # 计算成交量变化
        volume_change = quote_volume / (qv_mean + self.eps)
        state['volume_change_queue'].append(volume_change)

        # 需要足够的数据
        if len(state['mtm_queue']) < self.period or len(state['volume_change_queue']) < self.period:
            return None

        # 计算mtm均值
        mtm_mean = sum(state['mtm_queue']) / len(state['mtm_queue'])

        # 计算成交量变化均值
        volume_change_mean = sum(state['volume_change_queue']) / len(state['volume_change_queue'])

        # 计算因子值
        result = mtm_mean * volume_change_mean

        return result

    def __str__(self) -> str:
        return f"MtmVolResonance({self.period})"
