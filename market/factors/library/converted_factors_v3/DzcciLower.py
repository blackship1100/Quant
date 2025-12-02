#!/usr/bin/env python3
"""
DzcciLower因子 - 动态CCI下轨信号
基于CCI指标的下轨突破信号
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class DzcciLowerFactor(BaseFactor):
    """DzcciLower因子"""

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self.short_period = max(1, period // 4)
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算DzcciLower因子

        公式:
        TP = (HIGH + LOW + CLOSE) / 3
        MA = MA(TP, N)
        MD = MA(ABS(TP - MA), N)
        CCI = (TP - MA) / (0.015 * MD)
        CCI_MIDDLE = MA(CCI, N)
        CCI_LOWER = CCI_MIDDLE - 2 * STD(CCI, N)
        CCI_MA = MA(CCI, N/4)
        DzcciLower = CCI_LOWER - CCI_MA
        """
        if symbol not in self._states:
            self._states[symbol] = {
                'tp_queue': deque(maxlen=self.period),
                'cci_queue': deque(maxlen=self.period),
                'cci_short_queue': deque(maxlen=self.short_period)
            }

        state = self._states[symbol]

        # 计算TP
        tp = (market_data.high + market_data.low + market_data.close) / 3.0
        state['tp_queue'].append(tp)

        if len(state['tp_queue']) < self.period:
            return None

        # 计算MA(TP)
        ma_tp = sum(state['tp_queue']) / len(state['tp_queue'])

        # 计算MD
        md_list = [abs(x - ma_tp) for x in state['tp_queue']]
        md = sum(md_list) / len(md_list)

        # 计算CCI
        if md > 1e-9:
            cci = (tp - ma_tp) / (0.015 * md)
        else:
            cci = 0.0

        state['cci_queue'].append(cci)
        state['cci_short_queue'].append(cci)

        if len(state['cci_queue']) < self.period:
            return None

        # 计算CCI_MIDDLE
        cci_middle = sum(state['cci_queue']) / len(state['cci_queue'])

        # 计算STD(CCI)
        cci_list = list(state['cci_queue'])
        variance = sum((x - cci_middle) ** 2 for x in cci_list) / len(cci_list)
        cci_std = variance ** 0.5

        # 计算CCI_LOWER
        cci_lower = cci_middle - 2.0 * cci_std

        # 计算CCI_MA (短期均线)
        if len(state['cci_short_queue']) < self.short_period:
            return None

        cci_ma = sum(state['cci_short_queue']) / len(state['cci_short_queue'])

        # 返回信号
        return cci_lower - cci_ma

    def reset(self):
        """重置状态"""
        self._states.clear()
