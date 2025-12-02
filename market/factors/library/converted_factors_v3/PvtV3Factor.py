#!/usr/bin/env python3
"""
PvtV3因子 - 价格成交量趋势双均线差

原始公式:
PVT = close.pct_change() * volume
PVT_score = (PVT - PVT.rolling(n).mean()) / PVT.rolling(n).std()
PVT_sum = PVT_score.rolling(n).sum()
pvt_ma1 = PVT_sum.rolling(n).mean()
pvt_ma2 = PVT_sum.rolling(2*n).mean()
factor = pvt_ma1 - pvt_ma2

特征:
- PVT标准化后的累计和
- 短期与长期均线的差
- 衡量趋势变化
"""

from collections import deque
from typing import Optional, Dict, Any
import math
from market.factors.base import BaseFactor
from events import KlineEvent


class PvtV3Factor(BaseFactor):
    """
    PvtV3因子 - 价格成交量趋势双均线差

    计算逻辑:
    1. 计算PVT = (close - close_prev) / close_prev * volume
    2. 计算PVT_score = (PVT - mean(PVT_n)) / std(PVT_n)
    3. 计算PVT_sum = sum(PVT_score_n)
    4. pvt_ma1 = mean(PVT_sum_n)
    5. pvt_ma2 = mean(PVT_sum_2n)
    6. factor = pvt_ma1 - pvt_ma2

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算PvtV3因子"""
        close = market_data.close
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'pvt_queue': deque(maxlen=self.period),
                'pvt_score_queue': deque(maxlen=self.period),
                'pvt_sum_queue_short': deque(maxlen=self.period),
                'pvt_sum_queue_long': deque(maxlen=2 * self.period)
            }

        state = self._states[symbol]

        # 第一次调用
        if state['prev_close'] is None:
            state['prev_close'] = close
            return None

        # 计算PVT
        pct_change = (close - state['prev_close']) / (state['prev_close'] + self.eps)
        pvt = pct_change * volume
        state['pvt_queue'].append(pvt)
        state['prev_close'] = close

        # 需要足够的PVT数据
        if len(state['pvt_queue']) < self.period:
            return None

        # 计算PVT均值和标准差
        pvt_mean = sum(state['pvt_queue']) / len(state['pvt_queue'])
        pvt_var = sum((x - pvt_mean) ** 2 for x in state['pvt_queue']) / len(state['pvt_queue'])
        pvt_std = math.sqrt(pvt_var)

        # 计算PVT_score
        pvt_score = (pvt - pvt_mean) / (pvt_std + self.eps)
        state['pvt_score_queue'].append(pvt_score)

        # 需要足够的SCORE数据
        if len(state['pvt_score_queue']) < self.period:
            return None

        # 计算PVT_sum
        pvt_sum = sum(state['pvt_score_queue'])
        state['pvt_sum_queue_short'].append(pvt_sum)
        state['pvt_sum_queue_long'].append(pvt_sum)

        # 需要足够的SUM数据
        if len(state['pvt_sum_queue_long']) < 2 * self.period:
            return None

        # 计算双均线
        pvt_ma1 = sum(state['pvt_sum_queue_short']) / len(state['pvt_sum_queue_short'])
        pvt_ma2 = sum(state['pvt_sum_queue_long']) / len(state['pvt_sum_queue_long'])

        # 计算因子值
        result = pvt_ma1 - pvt_ma2

        return result

    def __str__(self) -> str:
        return f"PvtV3({self.period})"
