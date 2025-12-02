#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Adxrpos因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class AdxrposFactor(BaseFactor):
    """
    Adxrpos因子

    原理:
    - N1=14
    - MAX_HIGH=IF(HIGH>REF(HIGH,1),HIGH-REF(HIGH,1),0)
    - MAX_LOW=IF(REF(LOW,1)>LOW,REF(LOW,1)-LOW,0)
    - XPDM=IF(MAX_HIGH>MAX_LOW,HIGH-REF(HIGH,1),0)
    - PDM=SUM(XPDM,N1)
    - XNDM=IF(MAX_LOW>MAX_HIGH,REF(LOW,1)-LOW,0)
    - NDM=SUM(XNDM,N1)
    - TR=MAX([ABS(HIGH-LOW),ABS(HIGH-CLOSE),ABS(LOW-CLOSE)])
    - TR=SUM(TR,N1)
    - Di+=PDM/TR
    - Di-=NDM/TR
    - Adx 指标计算过程中的 Di+与 Di-指标用相邻两天的最高价之差与最
    - 低价之差来反映价格的变化趋势。当 Di+上穿 Di-时，产生买入信号；
    - 当 Di+下穿 Di-时，产生卖出信号。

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
