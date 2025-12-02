#!/usr/bin/env python3
"""
MtmBull因子 - 动量*ATR*主动买入占比

原始公式:
ma = close.rolling(n).mean()
mtm = (close / ma.shift(n) - 1) * 100
mtm_mean = mtm.rolling(n).mean()

tr = max(high - low, abs(high - close.shift(1)), abs(low - close.shift(1)))
ATR_abs = tr.rolling(n).mean()
ATR = ATR_abs / ma * 100

vma = quote_volume.rolling(n).mean()
taker_buy_ma = (taker_buy_volume / vma) * 100
taker_buy_mean = taker_buy_ma.rolling(n).mean()

MtmBull = mtm_mean * ATR * taker_buy_mean

特征:
- 使用收盘价MA的动量
- 结合ATR波动率
- 主动买入成交占比
- 多头力量综合指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MtmBullFactor(BaseFactor):
    """
    MtmBull因子 - 多头动量复合指标

    计算逻辑：
    1. 计算MA相对动量并求均值
    2. 计算ATR波动率(相对MA)
    3. 计算主动买入占比的均值
    4. 三者相乘

    参数：
    - period: 滚动周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算MtmBull因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low
        quote_volume = market_data.quote_volume
        taker_buy_volume = market_data.taker_buy_quote_asset_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period),
                'close_sum': 0.0,
                'ma_queue': deque(maxlen=self.period + 1),  # 需要shift(n)
                'last_close': None,
                'tr_queue': deque(maxlen=self.period),
                'tr_sum': 0.0,
                'quote_vol_queue': deque(maxlen=self.period),
                'quote_vol_sum': 0.0,
                'taker_buy_queue': deque(maxlen=self.period),
                'taker_buy_sum': 0.0,
                'mtm_queue': deque(maxlen=self.period),
                'mtm_sum': 0.0,
                'taker_buy_ma_queue': deque(maxlen=self.period),
                'taker_buy_ma_sum': 0.0
            }

        state = self._states[symbol]

        # 更新close队列和MA
        if len(state['close_queue']) == self.period:
            state['close_sum'] -= state['close_queue'][0]
        state['close_queue'].append(close)
        state['close_sum'] += close

        # 计算TR
        if state['last_close'] is not None:
            tr1 = high - low
            tr2 = abs(high - state['last_close'])
            tr3 = abs(low - state['last_close'])
            tr = max(tr1, tr2, tr3)
        else:
            tr = high - low
        state['last_close'] = close

        # 更新TR队列
        if len(state['tr_queue']) == self.period:
            state['tr_sum'] -= state['tr_queue'][0]
        state['tr_queue'].append(tr)
        state['tr_sum'] += tr

        # 更新成交量队列
        if len(state['quote_vol_queue']) == self.period:
            state['quote_vol_sum'] -= state['quote_vol_queue'][0]
            state['taker_buy_sum'] -= state['taker_buy_queue'][0]
        state['quote_vol_queue'].append(quote_volume)
        state['quote_vol_sum'] += quote_volume
        state['taker_buy_queue'].append(taker_buy_volume)
        state['taker_buy_sum'] += taker_buy_volume

        # 需要足够数据计算MA
        if len(state['close_queue']) < self.period:
            return None

        # 计算当前MA
        ma = state['close_sum'] / self.period
        state['ma_queue'].append(ma)

        # 需要足够MA数据计算动量
        if len(state['ma_queue']) < self.period + 1:
            return None

        # 计算动量
        old_ma = state['ma_queue'][0]
        mtm = (close / (old_ma + self.eps) - 1.0) * 100.0

        # 更新动量队列
        if len(state['mtm_queue']) == self.period:
            state['mtm_sum'] -= state['mtm_queue'][0]
        state['mtm_queue'].append(mtm)
        state['mtm_sum'] += mtm

        # 计算主动买入MA
        vma = state['quote_vol_sum'] / self.period
        taker_buy_ma = (taker_buy_volume / (vma + self.eps)) * 100.0

        # 更新taker_buy_ma队列
        if len(state['taker_buy_ma_queue']) == self.period:
            state['taker_buy_ma_sum'] -= state['taker_buy_ma_queue'][0]
        state['taker_buy_ma_queue'].append(taker_buy_ma)
        state['taker_buy_ma_sum'] += taker_buy_ma

        # 需要足够数据
        if len(state['mtm_queue']) < self.period:
            return None
        if len(state['taker_buy_ma_queue']) < self.period:
            return None
        if len(state['tr_queue']) < self.period:
            return None

        # 计算各组件
        mtm_mean = state['mtm_sum'] / self.period
        atr_abs = state['tr_sum'] / self.period
        atr = (atr_abs / (ma + self.eps)) * 100.0
        taker_buy_mean = state['taker_buy_ma_sum'] / self.period

        # 综合指标
        result = mtm_mean * atr * taker_buy_mean

        return result

    def __str__(self) -> str:
        return f"MtmBull({self.period})"
