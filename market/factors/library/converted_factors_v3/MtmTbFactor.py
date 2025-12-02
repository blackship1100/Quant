#!/usr/bin/env python3
"""
MtmTb因子 - 动量EWM乘以主动买盘比率

原始公式:
MtmMean = (close / close.shift(n) - 1).ewm(n, adjust=False).mean()
vma = quote_volume.rolling(n).mean()
taker_buy_ma = (taker_buy_quote_asset_volume / vma) * 100
taker_buy_mean = taker_buy_ma.rolling(n).mean()
factor = MtmMean * taker_buy_mean

特征:
- 动量使用EWM平滑
- 主动买盘占比的均值
- 动量与买盘强度的乘积
"""

from collections import deque
from typing import Optional, Dict, Any
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmTbFactor(BaseFactor):
    """
    MtmTb因子 - 动量EWM乘以主动买盘比率均值

    计算逻辑:
    1. 计算动量 mtm = close/close_n - 1
    2. 对动量进行EWM平滑
    3. 计算主动买盘比率 = taker_buy / quote_volume_mean * 100
    4. 计算主动买盘比率的均值
    5. factor = MtmMean * taker_buy_mean

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.alpha = 2.0 / (period + 1)
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmTb因子"""
        close = market_data.close
        quote_volume = market_data.quote_volume
        taker_buy = market_data.taker_buy_quote_asset_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'quote_volume_queue': deque(maxlen=self.period),
                'taker_buy_ma_queue': deque(maxlen=self.period),
                'mtm_ewm': None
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

        # 计算mtm的EWM
        if state['mtm_ewm'] is None:
            state['mtm_ewm'] = mtm
        else:
            state['mtm_ewm'] = self.alpha * mtm + (1.0 - self.alpha) * state['mtm_ewm']

        # 计算quote_volume均值
        vma = sum(state['quote_volume_queue']) / len(state['quote_volume_queue'])

        # 计算taker_buy_ma
        taker_buy_ma = (taker_buy / (vma + self.eps)) * 100.0
        state['taker_buy_ma_queue'].append(taker_buy_ma)

        # 需要足够的taker_buy_ma数据
        if len(state['taker_buy_ma_queue']) < self.period:
            return None

        # 计算taker_buy_mean
        taker_buy_mean = sum(state['taker_buy_ma_queue']) / len(state['taker_buy_ma_queue'])

        # 计算因子值
        result = state['mtm_ewm'] * taker_buy_mean

        return result

    def __str__(self) -> str:
        return f"MtmTb({self.period})"
