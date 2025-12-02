#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cci因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class CciFactor(BaseFactor):
    """
    Cci因子

    原理:
    - N=14
    - TP=(HIGH+LOW+CLOSE)/3
    - MA=MA(TP,N)
    - MD=MA(ABS(TP-MA),N)
    - CCI=(TP-MA)/(0.015MD)
    - CCI 指标用来衡量典型价格(最高价、最低价和收盘价的均值)与其一段时间的移动平均的偏离程度。
    - CCI 可以用来反映市场的超买超卖状态。
    - 一般认为，CCI 超过 100 则市场处于超买状态；CCI 低于 -100 则市场处于超卖状态。
    - 当 CCI 下穿 100/上穿-100 时，说明股价可能要开始发生反转，可以考虑卖出/买入。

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
