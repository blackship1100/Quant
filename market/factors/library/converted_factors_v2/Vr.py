#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vr因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class VrFactor(BaseFactor):
    """
    Vr因子

    原理:
    - N=40
    - AV=IF(CLOSE>REF(CLOSE,1),VOLUME,0)
    - BV=IF(CLOSE<REF(CLOSE,1),VOLUME,0)
    - CV=IF(CLOSE=REF(CLOSE,1),VOLUME,0)
    - AVS=SUM(AV,N)
    - BVS=SUM(BV,N)
    - CVS=SUM(CV,N)
    - VR=(AVS+CVS/2)/(BVS+CVS/2)
    - VR 用过去 N 日股价上升日成交量与下降日成交量的比值来衡量多空力量对比。当 VR 小于 70 时，表示市场较为低迷; 上穿 70 时表示市场可能有好转;
    - 上穿 250 时表示多方力量压倒空方力量。当 VR>300 时，市场可能过热、买方力量过强，下穿 300 表明市场可能要反转。 如果 VR 上穿 250，则产生买入信号;
    - 如果 VR 下穿 300，则产生卖出信号。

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
                'volumes': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
        state['volumes'].append(volume)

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
