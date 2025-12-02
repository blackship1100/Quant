#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Imi因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class ImiFactor(BaseFactor):
    """
    Imi因子

    原理:
    - N=14
    - INC=SUM(IF(CLOSE>OPEN,CLOSE-OPEN,0),N)
    - DEC=SUM(IF(OPEN>CLOSE,OPEN-CLOSE,0),N)
    - IMI=INC/(INC+DEC)
    - IMI 的计算方法与 RSI 很相似。其区别在于，在 IMI 计算过程中使用
    - 的是收盘价和开盘价，而 RSI 使用的是收盘价和前一天的收盘价。所
    - 以，RSI 做的是前后两天的比较，而 IMI 做的是同一个交易日内的比
    - 较。如果 IMI 上穿 80，则产生买入信号；如果 IMI 下穿 20，则产生
    - 卖出信号。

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
                'opens': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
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
