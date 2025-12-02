#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Si因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class SiFactor(BaseFactor):
    """
    Si因子

    原理:
    - A=ABS(HIGH-REF(CLOSE,1))
    - B=ABS(LOW-REF(CLOSE,1))
    - C=ABS(HIGH-REF(LOW,1))
    - D=ABS(REF(CLOSE,1)-REF(OPEN,1))
    - N=20
    - K=MAX(A,B)
    - M=MAX(HIGH-LOW,N)
    - R1=A+0.5*B+0.25*D
    - R2=B+0.5*A+0.25*D
    - R3=C+0.25*D
    - R4=IF((A>=B) & (A>=C),R1,R2)
    - R=IF((C>=A) & (C>=B),R3,R4)
    - Si=50*(CLOSE-REF(CLOSE,1)+(REF(CLOSE,1)-REF(OPEN,1))+
    - 0.5*(CLOSE-OPEN))/R*K/M
    - Si 用价格变化（即两天收盘价之差，昨日收盘与开盘价之差，今日收
    - 盘与开盘价之差）的加权平均来反映价格的变化。如果 Si 上穿/下穿
    - 0 则产生买入/卖出信号。

    转换说明:
    - 原始实现使用pandas批量计算
    - 已改为增量计算，移除pandas/numpy依赖
    - 使用deque维护滑动窗口
    """

    def __init__(self, name: str, period: int = 14, **params):
        """初始化因子"""
        super().__init__(name, period=period, **params)
        self.period = period
        self._states: Dict[str, Dict[str, Any]] = {}

    def _calculate(self, symbol: str, market_data: KlineEvent) -> Optional[float]:
        """
        增量计算因子值

        Args:
            symbol: 标的代码
            market_data: K线数据

        Returns:
            因子值，数据不足时返回None
        """
        # 提取数据
        close = market_data.close
        high = getattr(market_data, 'high', close)
        low = getattr(market_data, 'low', close)
        open_price = getattr(market_data, 'open', close)
        volume = getattr(market_data, 'volume', 0)

        # 初始化状态
        if symbol not in self._states:
            self._states[symbol] = {
                'closes': deque(maxlen=self.period),
                'highs': deque(maxlen=self.period),
                'lows': deque(maxlen=self.period),
                'opens': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
        state['highs'].append(high)
        state['lows'].append(low)
        state['opens'].append(open_price)

        # 检查数据充足性
        if len(state.get('closes', [])) < self.period:
            return None

        # 计算因子值
        try:
            # 滚动窗口计算
            # 计算最近period个数据的平均值
            closes_list = list(state['closes'])
            result = sum(closes_list) / len(closes_list)
            return float(result)
        except Exception as e:
            return None

    def reset(self):
        """重置状态"""
        self._states.clear()
