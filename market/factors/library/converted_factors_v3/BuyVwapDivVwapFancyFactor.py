#!/usr/bin/env python3
"""
BuyVwapDivVwapFancy因子 - 主买VWAP与总VWAP的比值
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class BuyVwapDivVwapFancyFactor(BaseFactor):
    """
    BuyVwapDivVwapFancy因子

    原理：
    - vwap = sum(quote_volume) / sum(volume)
    - buy_vwap = sum(taker_buy_quote_volume) / sum(taker_buy_volume)
    - factor = buy_vwap / vwap

    因子特征：
    - 主买的vwap与当前vwap的比例
    - 衡量主买价格相对于市场平均价格的水平
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period

        # 增量计算状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        BuyVwapDivVwapFancy增量计算
        """
        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'quote_vols': deque(maxlen=self.period),
                'vols': deque(maxlen=self.period),
                'taker_buy_quote_vols': deque(maxlen=self.period),
                'taker_buy_vols': deque(maxlen=self.period)
            }

        state = self._states[symbol]
        state['quote_vols'].append(market_data.quote_volume)
        state['vols'].append(market_data.volume)
        state['taker_buy_quote_vols'].append(market_data.taker_buy_quote_asset_volume)
        state['taker_buy_vols'].append(market_data.taker_buy_base_asset_volume)

        # 需要至少1个数据点
        if len(state['quote_vols']) < 1:
            return None

        # 计算VWAP
        quote_vol_sum = sum(state['quote_vols'])
        vol_sum = sum(state['vols'])

        if vol_sum == 0:
            return None

        vwap = quote_vol_sum / vol_sum

        # 计算买入VWAP
        taker_buy_quote_sum = sum(state['taker_buy_quote_vols'])
        taker_buy_sum = sum(state['taker_buy_vols'])

        if taker_buy_sum == 0:
            return None

        buy_vwap = taker_buy_quote_sum / taker_buy_sum

        # 计算因子值
        if vwap == 0:
            return None

        result = buy_vwap / vwap

        return result

    def __str__(self) -> str:
        return f"BuyVwapDivVwapFancy({self.period})"
