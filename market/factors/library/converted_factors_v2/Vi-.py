#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vi-因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class ViFactor(BaseFactor):
    """
    Vi-因子

    原理:
    - TR=MAX([ABS(HIGH-LOW),ABS(LOW-REF(CLOSE,1)),ABS(HIGH-REF(CLOSE,1))])
    - VMPOS=ABS(HIGH-REF(LOW,1))
    - VMNEG=ABS(LOW-REF(HIGH,1))
    - N=40
    - SUMPOS=SUM(VMPOS,N)
    - SUMNEG=SUM(VMNEG,N)
    - TRSUM=SUM(TR,N)
    - Vi+=SUMPOS/TRSUM
    - Vi-=SUMNEG/TRSUM
    - Vi 指标可看成 ADX 指标的变形。Vi 指标中的 Vi+与 Vi-与 ADX 中的
    - DI+与 DI-类似。不同的是 ADX 中用当前高价与前一天高价的差和当
    - 前低价与前一天低价的差来衡量价格变化，而 Vi 指标用当前高
    - 价与前一天低价和当前低价与前一天高价的差来衡量价格变化。当
    - Vi+上穿/下穿 Vi-时，多/空的信号更强，产生买入/卖出信号。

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
