#!/usr/bin/env python3
"""
MtmMeanV10因子 - 动量乘以波动率增强版本

原始公式:
mtm = close / close.shift(n) - 1
波动 = high.rolling(n).max() / low.rolling(n).min() - 1
每小时波动 = high / low - 1
每小时波动均值 = (每小时波动).rolling(n).mean()
factor = mtm.rolling(n).mean() * (波动 + 每小时波动均值)

特征:
- 结合动量均值和波动率
- 每小时波动均值增强波动性特征
- 动量与波动的乘积
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmMeanV10Factor(BaseFactor):
    """
    MtmMeanV10因子 - 动量均值乘以复合波动率

    计算逻辑:
    1. 计算n期动量 mtm = close/close_n - 1
    2. 计算n期波动 = max(high_n)/min(low_n) - 1
    3. 计算每小时波动 = high/low - 1
    4. 计算每小时波动均值
    5. factor = mtm均值 * (波动 + 每小时波动均值)

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmMeanV10因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'high_queue': deque(maxlen=self.period),
                'low_queue': deque(maxlen=self.period),
                'mtm_queue': deque(maxlen=self.period),
                'hourly_vol_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新close队列（需要n+1个来计算mtm）
        state['close_queue'].append(close)
        state['high_queue'].append(high)
        state['low_queue'].append(low)

        # 计算每小时波动
        hourly_vol = high / (low + self.eps) - 1.0
        state['hourly_vol_queue'].append(hourly_vol)

        # 需要足够的数据
        if len(state['close_queue']) < self.period + 1:
            return None

        # 计算mtm
        close_n = state['close_queue'][0]  # n期前的close
        mtm = close / (close_n + self.eps) - 1.0
        state['mtm_queue'].append(mtm)

        # 需要足够的mtm数据
        if len(state['mtm_queue']) < self.period:
            return None

        # 计算mtm均值
        mtm_mean = sum(state['mtm_queue']) / len(state['mtm_queue'])

        # 计算n期波动
        max_high = max(state['high_queue'])
        min_low = min(state['low_queue'])
        period_vol = max_high / (min_low + self.eps) - 1.0

        # 计算每小时波动均值
        hourly_vol_mean = sum(state['hourly_vol_queue']) / len(state['hourly_vol_queue'])

        # 计算因子值
        result = mtm_mean * (period_vol + hourly_vol_mean)

        return result

    def __str__(self) -> str:
        return f"MtmMeanV10({self.period})"
