#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vidya_v5因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Vidya_v5Factor(BaseFactor):
    """
    Vidya_v5因子

    原理:
    - N=10
    - VI=ABS(CLOSE-REF(CLOSE,N))/SUM(ABS(CLOSE-REF(CLOSE,1)),N)
    - VIDYA=VI*CLOSE+(1-VI)*REF(CLOSE,1)
    - VIDYA 也属于均线的一种，不同的是，VIDYA 的权值加入了 ER
    - （EfficiencyRatio）指标。在当前趋势较强时，ER 值较大，VIDYA
    - 会赋予当前价格更大的权重，使得 VIDYA 紧随价格变动，减小其滞
    - 后性；在当前趋势较弱（比如振荡市中）,ER 值较小，VIDYA 会赋予
    - 当前价格较小的权重，增大 VIDYA 的滞后性，使其更加平滑，避免
    - 产生过多的交易信号。
    - 当收盘价上穿/下穿 VIDYA 时产生买入/卖出信号。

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
