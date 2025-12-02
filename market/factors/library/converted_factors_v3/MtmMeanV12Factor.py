#!/usr/bin/env python3
"""
MtmMeanV12因子 - 动量乘以买盘比率

原始公式:
mtm = close / close.shift(n) - 1
mtm = mtm * taker_buy_quote_asset_volume / taker_buy_quote_asset_volume.rolling(n).mean()
factor = mtm.rolling(n).mean()

特征:
- 结合动量和主动买入强度
- 主动买入放大动量信号
- 动量的加权均值
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmMeanV12Factor(BaseFactor):
    """
    MtmMeanV12因子 - 动量乘以主动买盘比率

    计算逻辑:
    1. 计算n期动量 mtm = close/close_n - 1
    2. 计算主动买盘比率 = taker_buy / mean(taker_buy_n)
    3. 加权动量 = mtm * 主动买盘比率
    4. factor = mean(加权动量_n)

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmMeanV12因子"""
        close = market_data.close
        taker_buy = market_data.taker_buy_quote_asset_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'taker_buy_queue': deque(maxlen=self.period),
                'weighted_mtm_queue': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 更新队列
        state['close_queue'].append(close)
        state['taker_buy_queue'].append(taker_buy)

        # 需要足够的数据
        if len(state['close_queue']) < self.period + 1:
            return None

        # 计算mtm
        close_n = state['close_queue'][0]
        mtm = close / (close_n + self.eps) - 1.0

        # 计算主动买盘均值
        taker_buy_mean = sum(state['taker_buy_queue']) / len(state['taker_buy_queue'])

        # 计算加权动量
        weighted_mtm = mtm * taker_buy / (taker_buy_mean + self.eps)
        state['weighted_mtm_queue'].append(weighted_mtm)

        # 需要足够的weighted_mtm数据
        if len(state['weighted_mtm_queue']) < self.period:
            return None

        # 计算因子值 - 加权动量的均值
        result = sum(state['weighted_mtm_queue']) / len(state['weighted_mtm_queue'])

        return result

    def __str__(self) -> str:
        return f"MtmMeanV12({self.period})"
