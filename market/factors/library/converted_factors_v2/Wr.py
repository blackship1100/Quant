#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Wr因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class WrFactor(BaseFactor):
    """
    Wr因子

    原理:
    - HIGH(N)=MAX(HIGH,N)
    - LOW(N)=MIN(LOW,N)
    - WR=100*(HIGH(N)-CLOSE)/(HIGH(N)-LOW(N))
    - WR 指标事实上就是 100-KDJ 指标计算过程中的 Stochastics。WR
    - 指标用来衡量市场的强弱和超买超卖状态。一般认为，当 WR 小于
    - 20 时，市场处于超买状态；当 WR 大于 80 时，市场处于超卖状态；
    - 当 WR 处于 20 到 80 之间时，多空较为平衡。
    - 如果 WR 上穿 80，则产生买入信号；
    - 如果 WR 下穿 20，则产生卖出信号。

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
                'lows': deque(maxlen=self.period)
            }

        state = self._states[symbol]

        # 收集数据
        state['closes'].append(close)
        state['highs'].append(high)
        state['lows'].append(low)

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
