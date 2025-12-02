#!/usr/bin/env python3
"""
PvtV2因子 - 价格成交量趋势标准化版本

原始公式:
PVT = close.pct_change() * volume
PVT_score = (PVT - PVT.rolling(n).mean()) / PVT.rolling(n).std()
factor = PVT_score.rolling(n).sum()

特征:
- PVT的标准化版本
- Z-score标准化
- 累计和衡量趋势
"""

from collections import deque
from typing import Optional, Dict, Any
import math
from market.factors.base import BaseFactor
from events import KlineEvent


class PvtV2Factor(BaseFactor):
    """
    PvtV2因子 - 价格成交量趋势标准化

    计算逻辑:
    1. 计算PVT = (close - close_prev) / close_prev * volume
    2. 计算PVT_score = (PVT - mean(PVT_n)) / std(PVT_n)
    3. factor = sum(PVT_score_n)

    参数:
    - period: 滚动窗口周期，默认14
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.eps = 1e-9
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算PvtV2因子"""
        close = market_data.close
        volume = market_data.volume

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'prev_close': None,
                'pvt_queue': deque(maxlen=self.period),
                'pvt_score_queue': deque(maxlen=self.period)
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

        # 计算因子值 - SCORE的累计和
        result = sum(state['pvt_score_queue'])

        return result

    def __str__(self) -> str:
        return f"PvtV2({self.period})"
