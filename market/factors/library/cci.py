#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CCI因子 - 顺势指标 (完全增量计算版本)

CCI用于判断价格是否偏离统计平均值，识别超买超卖
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class CCIFactor(BaseFactor):
    """
    CCI因子 - 超买超卖类因子

    原理:
    - TP = (High + Low + Close) / 3  # 典型价格
    - MA = SMA(TP, period)
    - MD = Mean Deviation = SMA(|TP - MA|, period)
    - CCI = (TP - MA) / (0.015 * MD)

    因子特征:
    - CCI > 100: 超买区域
    - CCI < -100: 超卖区域
    - CCI在[-100, 100]之间: 正常区域
    - 常数0.015使得70%-80%的CCI值落在[-100, 100]区间
    """

    def __init__(self, name: str, period: int = 20, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """CCI增量计算"""
        # 计算典型价格
        tp = (market_data.high + market_data.low + market_data.close) / 3

        # 初始化
        if symbol not in self._states:
            self._states[symbol] = {
                'tp_queue': deque(maxlen=self.period),
                'tp_sum': 0.0
            }

        state = self._states[symbol]
        tp_queue = state['tp_queue']

        # 更新TP队列和sum
        if len(tp_queue) == self.period:
            state['tp_sum'] -= tp_queue[0]

        tp_queue.append(tp)
        state['tp_sum'] += tp

        # 数据不足
        if len(tp_queue) < self.period:
            return None

        # 计算MA
        ma = state['tp_sum'] / self.period

        # 计算平均绝对偏差
        mad = sum(abs(x - ma) for x in tp_queue) / self.period

        # 计算CCI
        if mad == 0:
            return 0.0

        cci = (tp - ma) / (0.015 * mad)

        return cci

    def get_signal(self, cci_value: float) -> str:
        """获取信号"""
        if cci_value > 100:
            return f"超买({cci_value:.1f})"
        elif cci_value < -100:
            return f"超卖({cci_value:.1f})"
        else:
            return f"正常({cci_value:.1f})"

    def __str__(self) -> str:
        return f"CCI({self.period})"
