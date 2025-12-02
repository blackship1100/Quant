#!/usr/bin/env python3
"""
TakerByRatio因子 - 主动买入占比
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TakerByRatioFactor(BaseFactor):
    """
    TakerByRatio因子 - 主动买入成交量占比

    原理：
    - 计算过去n期的主动买入量与总成交量的比值
    - 公式: SUM(taker_buy_volume, n) / SUM(volume, n)

    因子特征：
    - >0.5表示买方主导
    - <0.5表示卖方主导
    - 衡量市场情绪
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        TakerByRatio增量计算

        维护volume和buy_volume窗口
        """
        # 获取成交量数据
        volume = getattr(market_data, 'quote_volume', 0)
        buy_volume = getattr(market_data, 'taker_buy_quote_asset_volume', 0)

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'volume_window': deque(maxlen=self.period),
                'buy_volume_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 添加到窗口
        state['volume_window'].append(volume)
        state['buy_volume_window'].append(buy_volume)

        # 需要足够数据
        if len(state['volume_window']) < self.period:
            return None

        # 计算总和
        total_volume = sum(state['volume_window'])
        total_buy_volume = sum(state['buy_volume_window'])

        # 计算比率
        if total_volume == 0:
            result = 0.5
        else:
            result = total_buy_volume / total_volume

        return result
