#!/usr/bin/env python3
"""
TakerByRatioPerTrade因子 - 单笔主动买入占比
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class TakerByRatioPerTradeFactor(BaseFactor):
    """
    TakerByRatioPerTrade因子 - 标准化单笔主动买入占比

    原理：
    - 主动买入占比除以平均交易笔数
    - 公式: (SUM(buy_volume, n) / SUM(volume, n)) / MA(trade_num, n)

    因子特征：
    - 考虑交易频率的买入压力
    - 衡量单笔交易的买入强度
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        TakerByRatioPerTrade增量计算

        维护volume、buy_volume和trade_num窗口
        """
        # 获取数据
        volume = getattr(market_data, 'quote_volume', 0)
        buy_volume = getattr(market_data, 'taker_buy_quote_asset_volume', 0)
        trade_num = getattr(market_data, 'trade_num', 1)

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'volume_window': deque(maxlen=self.period),
                'buy_volume_window': deque(maxlen=self.period),
                'trade_num_window': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 添加到窗口
        state['volume_window'].append(volume)
        state['buy_volume_window'].append(buy_volume)
        state['trade_num_window'].append(trade_num)

        # 需要足够数据
        if len(state['volume_window']) < self.period:
            return None

        # 计算总和
        total_volume = sum(state['volume_window'])
        total_buy_volume = sum(state['buy_volume_window'])
        mean_trade_num = np.mean(state['trade_num_window'])

        # 计算因子
        if total_volume == 0 or mean_trade_num == 0:
            result = 0.0
        else:
            buy_ratio = total_buy_volume / total_volume
            result = buy_ratio / mean_trade_num

        return result
