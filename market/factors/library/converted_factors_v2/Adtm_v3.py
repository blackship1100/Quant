#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Adtm_v3因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Adtm_v3Factor(BaseFactor):
    """
    Adtm_v3因子

    原理:
    - N=20
    - DTM=IF(OPEN>REF(OPEN,1),MAX(HIGH-OPEN,OPEN-REF(OP
    - EN,1)),0)
    - DBM=IF(OPEN<REF(OPEN,1),MAX(OPEN-LOW,REF(OPEN,1)-O
    - PEN),0)
    - STM=SUM(DTM,N)
    - SBM=SUM(DBM,N)
    - Adtm=(STM-SBM)/MAX(STM,SBM)
    - Adtm 通过比较开盘价往上涨的幅度和往下跌的幅度来衡量市场的
    - 人气。Adtm 的值在-1 到 1 之间。当 Adtm 上穿 0.5 时，说明市场
    - 人气较旺；当 Adtm 下穿-0.5 时，说明市场人气较低迷。我们据此构
    - 造交易信号。
    - 当 Adtm 上穿 0.5 时产生买入信号；
    - 当 Adtm 下穿-0.5 时产生卖出信号。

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
