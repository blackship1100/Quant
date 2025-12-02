#!/usr/bin/env python3
"""
Adtm_v2因子 - 动态买卖气指标归一化版本
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class Adtm_v2Factor(BaseFactor):
    """
    Adtm_v2因子 - 动态买卖气指标归一化版本

    原始公式:
    DTM = IF(OPEN>REF(OPEN,1), MAX(HIGH-OPEN, OPEN-REF(OPEN,1)), 0)
    DBM = IF(OPEN<REF(OPEN,1), MAX(OPEN-LOW, REF(OPEN,1)-OPEN), 0)
    STM = SUM(DTM, N)
    SBM = SUM(DBM, N)
    signal = (STM - SBM) / MAX(STM, SBM)
    Adtm_v2 = scale_01(signal, N)  # 进行0-1归一化

    与Adtm的区别：在最后对结果进行了滚动窗口的0-1归一化处理

    实现说明:
    - 计算原始ADTM值
    - 使用滚动窗口进行0-1归一化
    - 返回归一化后的市场人气指标
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """增量计算Adtm_v2因子"""
        open_price = market_data.open
        high = market_data.high
        low = market_data.low

        if symbol not in self._states:
            self._states[symbol] = {
                'last_open': open_price,
                'dtm_queue': deque(maxlen=self.period),
                'dbm_queue': deque(maxlen=self.period),
                'signal_queue': deque(maxlen=self.period)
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
            signal = 0.0
        else:
            signal = (stm - sbm) / max_value

        # 保存signal用于归一化
        state['signal_queue'].append(signal)

        if len(state['signal_queue']) < self.period:
            return float(signal)

        # 进行0-1归一化
        signal_list = list(state['signal_queue'])
        min_val = min(signal_list)
        max_val = max(signal_list)

        if abs(max_val - min_val) < 1e-10:
            return 0.5

        result = (signal - min_val) / (max_val - min_val + 1e-10)
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
