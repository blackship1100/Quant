#!/usr/bin/env python3
"""
Msbt因子 - 复合动量*标准差动量*BBW*成交量波动

原始公式:
ma = close.rolling(n).mean()
std = close.rolling(n).std(ddof=0)

mtm = close / close.shift(n) - 1
mtm = mtm.rolling(n).mean()

s_mtm = std / std.shift(n) - 1
s_mtm = s_mtm.rolling(n).mean()

bbw = std / ma
bbw_mean = bbw.rolling(n).mean()

volatility = taker_buy_volume.rolling(n).sum() / taker_buy_volume.rolling(n/2).sum()

Msbt = mtm * s_mtm * bbw_mean * volatility

特征:
- 收盘价动量
- 标准差动量
- BBW波动率
- 成交量波动
- 四维复合指标
"""

import numpy as np
from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class MsbtFactor(BaseFactor):
    """
    Msbt因子 - 多维复合波动指标

    计算逻辑：
    1. 计算价格动量并平滑
    2. 计算标准差动量并平滑
    3. 计算BBW波动率并平滑
    4. 计算成交量波动率
    5. 四者相乘

    参数：
    - period: 滚动周期，默认20
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.half_period = int(0.5 * period)
        self.eps = 1e-9

        # 每个symbol的状态
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Msbt因子"""
        close = market_data.close
        taker_buy_volume = market_data.taker_buy_quote_asset_volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'close_queue': deque(maxlen=self.period + 1),
                'close_sum': 0.0,
                'close_sq_sum': 0.0,
                'close_for_ma': deque(maxlen=self.period),
                'std_queue': deque(maxlen=self.period + 1),
                'price_mtm_queue': deque(maxlen=self.period),
                'price_mtm_sum': 0.0,
                'std_mtm_queue': deque(maxlen=self.period),
                'std_mtm_sum': 0.0,
                'bbw_queue': deque(maxlen=self.period),
                'bbw_sum': 0.0,
                'taker_buy_queue': deque(maxlen=self.period),
                'taker_buy_sum_long': 0.0,
                'taker_buy_sum_short': 0.0
            }

        state = self._states[symbol]

        # 更新成交量队列
        state['taker_buy_queue'].append(taker_buy_volume)
        state['taker_buy_sum_long'] += taker_buy_volume
        if len(state['taker_buy_queue']) > self.period:
            state['taker_buy_sum_long'] -= state['taker_buy_queue'][0]

        # 更新短期成交量和
        if len(state['taker_buy_queue']) >= self.half_period:
            state['taker_buy_sum_short'] += taker_buy_volume
            if len(state['taker_buy_queue']) > self.half_period:
                state['taker_buy_sum_short'] -= state['taker_buy_queue'][-self.half_period - 1]

        # 更新close队列(用于MA和STD)
        if len(state['close_for_ma']) == self.period:
            old_close = state['close_for_ma'][0]
            state['close_sum'] -= old_close
            state['close_sq_sum'] -= old_close ** 2

        state['close_for_ma'].append(close)
        state['close_sum'] += close
        state['close_sq_sum'] += close ** 2

        # 更新close队列(用于动量)
        state['close_queue'].append(close)

        # 需要足够数据计算STD
        if len(state['close_for_ma']) < self.period:
            return None

        # 计算MA和STD
        ma = state['close_sum'] / self.period
        variance = (state['close_sq_sum'] / self.period) - (ma ** 2)
        std = np.sqrt(max(0, variance))

        # 更新STD队列
        state['std_queue'].append(std)

        # 计算BBW
        bbw = std / (ma + self.eps)
        if len(state['bbw_queue']) == self.period:
            state['bbw_sum'] -= state['bbw_queue'][0]
        state['bbw_queue'].append(bbw)
        state['bbw_sum'] += bbw

        # 需要足够数据计算动量
        if len(state['close_queue']) < self.period + 1:
            return None
        if len(state['std_queue']) < self.period + 1:
            return None

        # 计算价格动量
        old_close = state['close_queue'][0]
        price_mtm = (close - old_close) / (old_close + self.eps)

        if len(state['price_mtm_queue']) == self.period:
            state['price_mtm_sum'] -= state['price_mtm_queue'][0]
        state['price_mtm_queue'].append(price_mtm)
        state['price_mtm_sum'] += price_mtm

        # 计算标准差动量
        old_std = state['std_queue'][0]
        std_mtm = (std - old_std) / (old_std + self.eps)

        if len(state['std_mtm_queue']) == self.period:
            state['std_mtm_sum'] -= state['std_mtm_queue'][0]
        state['std_mtm_queue'].append(std_mtm)
        state['std_mtm_sum'] += std_mtm

        # 需要足够数据
        if len(state['price_mtm_queue']) < self.period:
            return None
        if len(state['std_mtm_queue']) < self.period:
            return None
        if len(state['bbw_queue']) < self.period:
            return None
        if len(state['taker_buy_queue']) < self.period:
            return None

        # 计算各组件
        mtm = state['price_mtm_sum'] / self.period
        s_mtm = state['std_mtm_sum'] / self.period
        bbw_mean = state['bbw_sum'] / self.period

        # 成交量波动率
        volatility = state['taker_buy_sum_long'] / (state['taker_buy_sum_short'] + self.eps)

        # 综合指标
        result = mtm * s_mtm * bbw_mean * volatility

        return result

    def __str__(self) -> str:
        return f"Msbt({self.period})"
