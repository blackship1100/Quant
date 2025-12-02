#!/usr/bin/env python3
"""
BuyVolRatioFancy因子 - 主买成交量比例
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BuyVolRatioFancyFactor(BaseFactor):
    """
    BuyVolRatioFancy因子

    原理：
    - 过去N分钟的主买比例
    - factor = sum(taker_buy_quote_volume, n) / sum(quote_volume, n)

    因子特征：
    - 衡量市场买入力度
    - 值越大说明主动买盘越强
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        BuyVolRatioFancy增量计算
        """
        taker_buy = market_data.taker_buy_quote_asset_volume
        quote_vol = market_data.quote_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'taker_buy_vols': deque(maxlen=self.period),
                'quote_vols': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['taker_buy_vols'].append(taker_buy)
        state['quote_vols'].append(quote_vol)

        # 需要至少1个数据点即可开始计算
        if len(state['taker_buy_vols']) < 1:
            return None

        # 计算总和
        taker_buy_sum = sum(state['taker_buy_vols'])
        quote_vol_sum = sum(state['quote_vols'])

        # 计算因子值
        if quote_vol_sum == 0:
            return None

        result = taker_buy_sum / quote_vol_sum

        return result

    def __str__(self) -> str:
        return f"BuyVolRatioFancy({self.period})"
