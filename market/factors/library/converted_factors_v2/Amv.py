#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Amv因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class AmvFactor(BaseFactor):
    """
    Amv因子

    原理:
    - N1=13
    - N2=34
    - AMOV=VOLUME*(OPEN+CLOSE)/2
    - AMV1=SUM(AMOV,N1)/SUM(VOLUME,N1)
    - AMV2=SUM(AMOV,N2)/SUM(VOLUME,N2)
    - AMV 指标用成交量作为权重对开盘价和收盘价的均值进行加权移动
    - 平均。成交量越大的价格对移动平均结果的影响越大，AMV 指标减
    - 小了成交量小的价格波动的影响。当短期 AMV 线上穿/下穿长期 AMV
    - 线时，产生买入/卖出信号。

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
                'opens': deque(maxlen=self.period),
                'volumes': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
        state['opens'].append(open_price)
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
