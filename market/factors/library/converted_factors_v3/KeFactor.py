#!/usr/bin/env python3
"""
Ke因子 - 动量*成交量标准化*价格变化平方

原始公式:
volume_avg = volume.rolling(n).mean()
volume_stander = volume / volume_avg
price_change = close.pct_change(n)
Ke = (price_change / (abs(price_change) + eps)) * volume_stander * price_change^2

特征:
- 结合价格动量、成交量和价格变化幅度
- 使用符号函数保留方向
- 平方放大价格变化的影响
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class KeFactor(BaseFactor):
    """
    Ke因子 - 价格动量与成交量结合的复合因子

    计算逻辑：
    1. 计算成交量的滚动平均及标准化比率
    2. 计算n期价格变化率
    3. 组合公式: sign(price_change) * volume_ratio * price_change^2

    参数：
    - period: 滚动窗口周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Ke因子"""
        close = market_data.close
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),  # 需要n+1个数据计算n期变化
                'volume_queue': deque(maxlen=self.period),
                'volume_sum': 0.0
            }

        state = self._states[symbol]

        # 更新成交量队列和累计和
        if len(state['volume_queue']) == self.period:
            state['volume_sum'] -= state['volume_queue'][0]

        state['volume_queue'].append(volume)
        state['volume_sum'] += volume

        # 更新价格队列
        state['close_queue'].append(close)

        # 需要足够的数据
        if len(state['close_queue']) < self.period + 1:
            return None
        if len(state['volume_queue']) < self.period:
            return None

        # 计算成交量标准化比率
        volume_avg = state['volume_sum'] / self.period
        volume_stander = volume / (volume_avg + self.eps)

        # 计算n期价格变化率
        old_close = state['close_queue'][0]
        price_change = (close - old_close) / (old_close + self.eps)

        # 计算Ke因子
        # sign(price_change) * volume_stander * price_change^2
        sign = 1.0 if price_change >= 0 else -1.0
        result = sign * volume_stander * (price_change ** 2)

        return result

    def __str__(self) -> str:
        return f"Ke({self.period})"
