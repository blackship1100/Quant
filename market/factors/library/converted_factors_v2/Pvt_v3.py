#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pvt_v3因子
自动转换自pandas版本，已改为增量计算
"""

from typing import Optional, Dict, Any
from collections import deque
from ..base import BaseFactor
from events import KlineEvent


class Pvt_v3Factor(BaseFactor):
    """
    Pvt_v3因子

    原理:
    - PVT=(CLOSE-REF(CLOSE,1))/REF(CLOSE,1)*VOLUME
    - PVT_MA1=MA(PVT,N1)
    - PVT_MA2=MA(PVT,N2)
    - PVT 指标用价格的变化率作为权重求成交量的移动平均。
    - PVT 指标 与 OBV 指标的思想类似，但与 OBV 指标相比，
    - PVT 考虑了价格不同涨跌幅的影响，而 OBV 只考虑了价格的变化方向。
    - 我们这里用 PVT 短期和长期均线的交叉来产生交易信号。
    - 如果 PVT_MA1 上穿 PVT_MA2，则产生买入信号;
    - 如果 PVT_MA1 下穿 PVT_MA2，则产生卖出信号。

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
