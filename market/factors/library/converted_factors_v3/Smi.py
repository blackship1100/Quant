#!/usr/bin/env python3
"""
Smi因子 - 简单均线类因子
"""

from typing import Optional, Dict, Any
from collections import deque
from market.factors.base import BaseFactor
from events import KlineEvent


class SmiFactor(BaseFactor):
    """
    Smi因子

    原理:
    N1=20
        N2=20
        N3=20
        M=(MAX(HIGH,N1)+MIN(LOW,N1))/2
        D=CLOSE-M
        DS=EMA(EMA(D,N2),N2)
        DHL=EMA(EMA(MAX(HIGH,N1)-MIN(LOW,N1),N2),N2)
        SMI=100*DS/DHL
        SMIMA=MA(SMI,N3)
        SMI 指标可以看作 KDJ 指标的变形。不同的是，KD 指标衡量的是当
        天收盘价位于最近 N 天的最高价和最低价之间的位置，而 SMI 指标
        是衡量当天收盘价与最近 N 天的最高价与最低价均值之间的距离。我
        们用 SMI 指标上穿/下穿其均线产生买入/卖出信号。

    实现说明:
    - 类型: 简单均线类因子
    - 计算方式: 基于滚动窗口的统计
    - ⚠️  需要验证: 请对照原始公式检查计算逻辑
    """

    def __init__(self, name: str, period: int = 14, **params):
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算

        ⚠️  警告: 此代码为自动生成的模板，需要人工验证！
        """
        current_close = market_data.close

        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
            }
            return None

        state = self._states[symbol]
        state['closes'].append(current_close)

        if len(state['closes']) < self.period:
            return None

        # TODO: 根据原始公式调整计算逻辑
        ma = sum(state['closes']) / len(state['closes'])

        if abs(ma) < 1e-8:
            return 0.0

        result = current_close / ma - 1.0
        return float(result)

    def reset(self):
        """重置状态"""
        self._states.clear()
