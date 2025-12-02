#!/usr/bin/env python3
"""
Adtm因子 - 动态买卖气指标
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class AdtmFactor(BaseFactor):
    """
    Adtm因子 - 动态买卖气指标

    原始公式:
    DTM = IF(OPEN>REF(OPEN,1), MAX(HIGH-OPEN, OPEN-REF(OPEN,1)), 0)
    DBM = IF(OPEN<REF(OPEN,1), MAX(OPEN-LOW, REF(OPEN,1)-OPEN), 0)
    STM = SUM(DTM, N)
    SBM = SUM(DBM, N)
    ADTM = (STM - SBM) / MAX(STM, SBM)

    ADTM 通过比较开盘价往上涨的幅度和往下跌的幅度来衡量市场的
    人气。ADTM 的值在-1 到 1 之间。当 ADTM 上穿 0.5 时，说明市场
    人气较旺；当 ADTM 下穿-0.5 时，说明市场人气较低迷。

    实现说明:
    - 基于开盘价变化计算DTM和DBM
    - 使用滚动窗口计算STM和SBM
    - 返回归一化的市场人气指标
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Adtm因子"""
        open_price = market_data.open
        high = market_data.high
        low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'last_open': open_price,
                'dtm_queue': deque(maxlen=self.period),
                'dbm_queue': deque(maxlen=self.period)
            }
            return None

        state = self._states[symbol]
        diff_open = open_price - state['last_open']

        # 计算DTM
        if open_price > state['last_open']:
            h_o = high - open_price
            dtm = max(h_o, diff_open)
        else:
            dtm = 0.0

        # 计算DBM
        if open_price < state['last_open']:
            o_l = open_price - low
            dbm = max(o_l, -diff_open)
        else:
            dbm = 0.0

        state['last_open'] = open_price
        state['dtm_queue'].append(dtm)
        state['dbm_queue'].append(dbm)

        if len(state['dtm_queue']) < self.period:
            return None

        # 计算STM和SBM
        stm = sum(state['dtm_queue'])
        sbm = sum(state['dbm_queue'])
        max_value = max(stm, sbm)

        if abs(max_value) < 1e-10:
            return 0.0

        result = (stm - sbm) / max_value
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
