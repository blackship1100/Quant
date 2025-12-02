#!/usr/bin/env python3
"""
Mtam因子 - 动量*主动成交占比*ATR波动率

原始公式:
mtm = close / close.shift(n) - 1
taker_by_ratio = taker_buy_volume.rolling(n).sum() / quote_volume.rolling(n).sum()
tr = max(high - low, abs(high - close.shift(1)), abs(low - close.shift(1)))
atr = tr.rolling(n).mean()
wd_atr = atr / close.rolling(n).mean()
mtm_combined = mtm * taker_by_ratio * wd_atr
Mtam = mtm_combined.rolling(n).mean()

特征:
- 结合动量、主动成交占比和波动率
- 三者相乘后再平滑
- 综合多维度市场信息
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MtamFactor(BaseFactor):
    """
    Mtam因子 - 动量*主动成交占比*波动率复合指标

    计算逻辑：
    1. 计算n期动量
    2. 计算主动买入成交占比
    3. 计算ATR波动率(相对价格归一化)
    4. 三者相乘后求均值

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
        """增量计算Mtam因子"""
        close = market_data.close
        high = market_data.high
        low = market_data.low
        quote_volume = market_data.quote_volume
        taker_buy_volume = market_data.taker_buy_quote_asset_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'close_sum': 0.0,
                'close_for_ma': deque(maxlen=self.period),
                'last_close': None,
                'quote_vol_queue': deque(maxlen=self.period),
                'quote_vol_sum': 0.0,
                'taker_buy_queue': deque(maxlen=self.period),
                'taker_buy_sum': 0.0,
                'tr_queue': deque(maxlen=self.period),
                'tr_sum': 0.0,
                'mtm_combined_queue': deque(maxlen=self.period),
                'mtm_combined_sum': 0.0
            }

        state = self._states[symbol]

        # 更新成交量数据
        if len(state['quote_vol_queue']) == self.period:
            state['quote_vol_sum'] -= state['quote_vol_queue'][0]
            state['taker_buy_sum'] -= state['taker_buy_queue'][0]
        state['quote_vol_queue'].append(quote_volume)
        state['quote_vol_sum'] += quote_volume
        state['taker_buy_queue'].append(taker_buy_volume)
        state['taker_buy_sum'] += taker_buy_volume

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

        # 更新close队列(用于MA)
        if len(state['close_for_ma']) == self.period:
            state['close_sum'] -= state['close_for_ma'][0]
        state['close_for_ma'].append(close)
        state['close_sum'] += close

        # 更新close队列(用于动量)
        state['close_queue'].append(close)

        # 需要足够数据
        if len(state['close_queue']) < self.period + 1:
            return None
        if len(state['quote_vol_queue']) < self.period:
            return None
        if len(state['tr_queue']) < self.period:
            return None

        # 计算各组件
        # 1. 动量
        old_close = state['close_queue'][0]
        mtm = (close - old_close) / (old_close + self.eps)

        # 2. 主动成交占比
        taker_by_ratio = state['taker_buy_sum'] / (state['quote_vol_sum'] + self.eps)

        # 3. ATR波动率
        atr = state['tr_sum'] / self.period
        avg_price = state['close_sum'] / self.period
        wd_atr = atr / (avg_price + self.eps)

        # 综合指标
        mtm_combined = mtm * taker_by_ratio * wd_atr

        # 更新综合指标队列
        if len(state['mtm_combined_queue']) == self.period:
            state['mtm_combined_sum'] -= state['mtm_combined_queue'][0]
        state['mtm_combined_queue'].append(mtm_combined)
        state['mtm_combined_sum'] += mtm_combined

        # 需要足够的综合指标数据
        if len(state['mtm_combined_queue']) < self.period:
            return None

        # 计算均值
        result = state['mtm_combined_sum'] / self.period

        return result

    def __str__(self) -> str:
        return f"Mtam({self.period})"
